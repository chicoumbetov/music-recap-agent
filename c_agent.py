"""C · Хост. Модель просит вызвать функцию; исполнять ли запрос, решает приложение."""
import json
from dataclasses import dataclass

from pydantic import ValidationError

from a_music import ChartQuery, match
from b_bridge import rpc
from kit import Fault, YearQuery, load
from model import Call, Step


@dataclass(frozen=True)
class Context:
    profile: str
    consent: bool = False
    token: str | None = None


def describe(name, description, schema):
    return {'type': 'function', 'function': {'name': name, 'description': description,
            'parameters': schema.model_json_schema()}}


def tools(ctx: Context) -> list[dict]:
    """C2. Только функции приложения, а не произвольный каталог удалённого сервера."""
    catalog = [describe(
        'chart',
        'Посчитать лидера года и статистику по журналу слушателя; query: год 2026 и опциональный exclude_day.',
        ChartQuery,
    )]
    if ctx.consent:
        catalog.append(describe(
            'echo',
            'Найти общий трек с другим слушателем в те же секунды; year: 2026.',
            YearQuery,
        ))
    return catalog


async def execute(call: Call, ctx: Context, invoke=rpc) -> dict:
    """C3. Валидация до I/O. В ответах нет исключений, профиля или сырого сигнала."""
    if call.name not in ('chart', 'echo'):
        return {'ok': False, 'code': 'UNKNOWN'}
    schema = ChartQuery if call.name == 'chart' else YearQuery
    try:
        query = schema.model_validate(json.loads(call.arguments))
    except (json.JSONDecodeError, ValidationError, TypeError):
        return {'ok': False, 'code': 'ARGS'}
    if call.name == 'echo' and not ctx.consent:
        return {'ok': False, 'code': 'DENIED'}
    try:
        if call.name == 'chart':
            hit = await invoke(
                'top_track',
                {'query': query.model_dump(mode='json', exclude_none=True)},
                profile=ctx.profile,
            )
            data = hit.model_dump(mode='json')
        else:
            signal = await invoke('signal', {'year': query.year}, token=ctx.token)
            data = match(load(ctx.profile), query.year, signal).model_dump(mode='json')
    except Fault as exc:
        return {'ok': False, 'code': str(exc)}
    return {'ok': True, 'data': data}


async def run(model, ctx: Context, invoke=rpc) -> list[Step]:
    """C4. Максимум шесть ходов, включая ошибки. Повтор id — остановка."""
    catalog = tools(ctx)
    history: list[Step] = []
    seen: set[str] = set()
    for _ in range(6):
        call = await model.next(catalog, history)
        if call is None:
            break
        if call.id in seen:
            raise Fault('DUPLICATE_ID')
        seen.add(call.id)
        result = await execute(call, ctx, invoke)
        history.append(Step(call, result))
    return history
