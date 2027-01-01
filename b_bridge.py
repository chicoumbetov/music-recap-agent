"""B · MCP-клиент. Одна короткая сессия на чтение. Не доверяйте тексту от сервера."""
import asyncio
import sys
import traceback
from contextlib import asynccontextmanager

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client
from mcp.types import InitializeResult
from pydantic import ValidationError

from kit import Fault, Hit, ROOT, Signal

URL = 'http://127.0.0.1:8765/mcp'

ALLOWED = {'top_track': Hit, 'signal': Signal}
VERSIONS = {'2025-06-18', '2025-11-25'}  # политика учебного приложения


def check(hello: InitializeResult) -> None:
    """B2. Версия протокола и возможность tools. Это ещё не доступ к signal."""
    if hello.protocolVersion not in VERSIONS:
        raise Fault('VERSION')
    capabilities = getattr(hello, 'capabilities', None)
    if getattr(capabilities, 'tools', None) is None:
        raise Fault('CAPABILITY')


async def read_tool(session, name: str, args: dict) -> Hit | Signal:
    """B3. Оба учебных сервера отдают каталог на одной странице."""
    if name not in ALLOWED:
        raise Fault('TOOL')
    hello = await session.initialize()
    check(hello)
    catalog = await session.list_tools()
    tools = getattr(catalog, 'tools', None)
    if not isinstance(tools, list):
        raise Fault('TOOL')
    tool = next((t for t in tools if getattr(t, 'name', None) == name), None)
    if tool is None:
        raise Fault('TOOL')

    schema = getattr(tool, 'inputSchema', None)
    if not isinstance(schema, dict) or schema.get('type') != 'object':
        raise Fault('CONTRACT')
    required = schema.get('required')
    if (not isinstance(required, list) or not all(isinstance(k, str) for k in required)
            or not isinstance(args, dict) or set(required) != set(args)):
        raise Fault('CONTRACT')

    output_schema = getattr(tool, 'outputSchema', None)
    if not isinstance(output_schema, dict) or not output_schema:
        raise Fault('CONTRACT')

    result = await session.call_tool(name, arguments=args)
    if getattr(result, 'isError', False):
        raise Fault('TOOL_ERROR')
    try:
        return ALLOWED[name].model_validate(getattr(result, 'structuredContent', None))
    except ValidationError:
        raise Fault('CONTRACT') from None


@asynccontextmanager
async def channel(name: str, profile: str, token: str | None):
    """B4. Верните пару потоков чтения/записи внутри async with."""
    if name == 'top_track':
        params = StdioServerParameters(
            command=sys.executable,
            args=[str(ROOT / 'library.py'), profile],
        )
        async with stdio_client(params) as streams:
            yield streams
        return
    if name == 'signal':
        headers = {'Authorization': f'Bearer {token}'} if token else {}
        async with httpx.AsyncClient(headers=headers, trust_env=False) as http_client:
            async with streamable_http_client(URL, http_client=http_client) as streams:
                yield streams[0], streams[1]
        return
    raise Fault('TOOL')


def root(exc: BaseException) -> BaseException:
    """SDK и anyio могут завернуть исходную ошибку в несколько ExceptionGroup."""
    while isinstance(exc, BaseExceptionGroup):
        exc = exc.exceptions[0]
    return exc


def classify(exc: BaseException) -> str:
    if isinstance(exc, Fault):
        return str(exc)
    if isinstance(exc, httpx.HTTPStatusError):
        return {401: 'AUTH', 403: 'SCOPE'}.get(exc.response.status_code, 'UNAVAILABLE')
    if isinstance(exc, RuntimeError):
        if 'Unsupported protocol version' in str(exc):
            return 'VERSION'
        # SDK 1.30 may reject the wire result before the host sees structuredContent.
        if 'structured content' in str(exc) or 'Invalid schema for tool' in str(exc):
            return 'CONTRACT'
    if isinstance(exc, (TimeoutError, httpx.TimeoutException)):
        return 'TIMEOUT'
    return 'UNAVAILABLE'


async def rpc(name: str, args: dict, *, profile='aya', token=None) -> Hit | Signal:
    try:
        async with asyncio.timeout(8):
            async with channel(name, profile, token) as streams:
                async with ClientSession(*streams) as session:
                    return await read_tool(session, name, args)
    except Exception as exc:
        cause = root(exc)
        if isinstance(cause, NotImplementedError):
            raise cause from None
        code = classify(cause)
        # Подробности — разработчику в stderr. Модель и карточки получают только код.
        if isinstance(cause, httpx.TransportError):
            print(f'[rpc] {name}: {type(cause).__name__}. Радио запущено?', file=sys.stderr)
        elif code == 'UNAVAILABLE':
            traceback.print_exception(cause, file=sys.stderr)
        raise Fault(code) from None
