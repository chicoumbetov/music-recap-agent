"""C · Хост. Модель просит вызвать функцию; исполнять ли запрос, решает приложение."""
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
    # TODO C2 · см. SIDE_B.pdf, раздел C2
    raise NotImplementedError("C2")


async def execute(call: Call, ctx: Context, invoke=rpc) -> dict:
    """C3. Валидация до I/O. В ответах нет исключений, профиля или сырого сигнала."""
    # TODO C3 · см. SIDE_B.pdf, раздел C3
    raise NotImplementedError("C3")


async def run(model, ctx: Context, invoke=rpc) -> list[Step]:
    """C4. Максимум шесть ходов, включая ошибки. Повтор id — остановка."""
    # TODO C4 · см. SIDE_B.pdf, раздел C4
    raise NotImplementedError("C4")
