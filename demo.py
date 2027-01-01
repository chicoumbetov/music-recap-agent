"""Готовый интерфейс. Генерирует личный HTML, наружу ничего не отправляет в replay."""
import argparse
import asyncio
import json
import logging
from pathlib import Path

from a_music import ChartQuery
from c_agent import Context, run
from kit import Echo, Fault, Hit, ROOT
from model import Live, Step, Tape, provider


def pair(history: list[Step]) -> tuple[Hit, Hit]:
    """Проверяем связь запросов и явные противоречия, не пересчитывая чарт за студента."""
    first = None
    for step in history:
        if step.call.name != 'chart' or not step.result['ok']:
            continue
        query = ChartQuery.model_validate_json(step.call.arguments)
        hit = Hit.model_validate(step.result['data'])
        if first is None and query.exclude_day is None:
            first = hit
        elif first and query.exclude_day == first.peak_day:
            if hit.peak_day == query.exclude_day:
                raise Fault('NO_PROOF')
            if hit.track == first.track and hit.plays != first.plays - first.peak_plays:
                raise Fault('NO_PROOF')
            return first, hit
    raise Fault('NO_PROOF')


def render(history, profile: str) -> Path:
    a, b = pair(history)
    # После ARGS модель может прислать исправленный запрос.
    echo = next((s.result for s in reversed(history) if s.call.name == 'echo'), None)
    if echo and echo['ok']:
        echo = Echo.model_validate(echo['data']).model_dump(mode='json')
    else:
        echo = {'code': echo['code'] if echo else 'SKIPPED'}
    data = dict(a=a.model_dump(mode='json'), b=b.model_dump(mode='json'), echo=echo,
                trace=[f"{i} · {s.call.name if s.call.name in ('chart','echo') else '?'} → "
                + s.result.get('code', 'OK') for i, s in enumerate(history, 1)])
    payload = json.dumps(data, ensure_ascii=False).replace('<', r'\u003c')
    html = (ROOT / 'story.template.html').read_text(encoding='utf-8')
    # Итоговый файл — только после ответа радио. Отказы сохраняем рядом, чтобы не затереть его.
    code = echo.get('code', 'OK')
    suffix = '' if code in ('OK', 'NO_MATCH') else '-' + code.lower()
    path = Path(f'story-{profile}{suffix}.html')
    path.write_text(html.replace('/*STORY*/null', payload), encoding='utf-8')
    return path


async def main(args):
    ctx = Context(args.profile, args.duet, args.token)
    history = await run(Live() if args.live else Tape(), ctx)
    for step in history:
        print(step.call.id, step.call.name, step.result.get('code', 'OK'))
    print('Личная история:', render(history, args.profile).resolve().as_uri())


if __name__ == '__main__':
    logging.disable(logging.INFO)
    parser = argparse.ArgumentParser()
    parser.add_argument('--profile', choices=('aya', 'tim'), default='aya')
    parser.add_argument('--duet', action='store_true', help='разрешить обращение к радио')
    parser.add_argument('--token', default='demo-duo', help='только учебные значения')
    parser.add_argument('--live', action='store_true', help='платный OpenAI вместо Tape')
    args = parser.parse_args()
    if args.live:
        try:
            provider()
        except Fault:
            parser.error('для --live проверьте настройки LLM в .env (образец — .env.example)')
    try:
        asyncio.run(main(args))
    except Fault as exc:
        raise SystemExit(f'История остановлена: {exc}') from None
