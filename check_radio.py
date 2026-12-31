"""Сначала запустите uv run python radio.py в другом терминале."""
import asyncio
import logging

from b_bridge import rpc
from kit import Fault


async def main():
    for token, expected in [(None, 'AUTH'), ('demo-muted', 'SCOPE'), ('demo-empty', 'TOOL_ERROR'), ('demo-duo', 'OK')]:
        try:
            await rpc('signal', {'year': 2026}, token=token)
            actual = 'OK'
        except Fault as exc:
            actual = str(exc)
        print(token or 'без пропуска', '→', actual)
        if actual != expected:
            raise SystemExit(f'Ожидали {expected}. Проверьте radio.py и b_bridge.py.')


if __name__ == '__main__':
    logging.disable(logging.INFO)
    asyncio.run(main())
