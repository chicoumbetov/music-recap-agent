import asyncio
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock

import pytest

from b_bridge import check, read_tool, rpc
from kit import Fault, Signal


def hello(version='2025-11-25', tools=True):
    return NS(protocolVersion=version, capabilities=NS(tools={} if tools else None))


def session():
    tool = NS(name='signal', inputSchema={'type': 'object', 'required': ['year']},
              outputSchema=Signal.model_json_schema())
    result = NS(isError=False, structuredContent={
        'at': '2026-01-01T05:00:00Z', 'track': 's', 'seconds': 55})
    return NS(initialize=AsyncMock(return_value=hello()),
              list_tools=AsyncMock(return_value=NS(tools=[tool])),
              call_tool=AsyncMock(spec=lambda name, arguments: None, return_value=result))


@pytest.mark.parametrize('version', ['2025-11-25', '2025-06-18'])
def test_supported(version):
    check(hello(version))  # tools={} — возможность заявлена!


def test_valid_call():
    s = session()
    sig = asyncio.run(read_tool(s, 'signal', {'year': 2026}))
    assert isinstance(sig, Signal) and sig.seconds == 55
    s.initialize.assert_awaited_once()
    s.list_tools.assert_awaited_once()
    s.call_tool.assert_awaited_once_with('signal', arguments={'year': 2026})


@pytest.mark.parametrize('code', ['VERSION', 'CAPABILITY', 'TOOL', 'CONTRACT'])
def test_stop_before_call(code):
    s = session()
    if code == 'VERSION':
        s.initialize.return_value = hello('2025-03-26')
    elif code == 'CAPABILITY':
        s.initialize.return_value = hello(tools=False)
    elif code == 'TOOL':
        s.list_tools.return_value.tools[0].name = 'signal_v2'
    else:
        s.list_tools.return_value.tools[0].inputSchema['required'].append('private_id')
    with pytest.raises(Fault, match=code):
        asyncio.run(read_tool(s, 'signal', {'year': 2026}))
    s.call_tool.assert_not_awaited()
    if code in ('CAPABILITY', 'VERSION'):
        s.list_tools.assert_not_awaited()


@pytest.mark.parametrize('error, code', [(True, 'TOOL_ERROR'), (False, 'CONTRACT')])
def test_bad_result(error, code):
    s = session()
    s.call_tool.return_value = NS(isError=error, structuredContent={'seconds': 'not a number'})
    with pytest.raises(Fault, match=code):
        asyncio.run(read_tool(s, 'signal', {'year': 2026}))


@pytest.mark.parametrize('field, value', [
    ('type', 'array'), ('required', None), ('required', 'year'), ('required', [[]]),
])
def test_bad_input_schema(field, value):
    s = session()
    s.list_tools.return_value.tools[0].inputSchema[field] = value
    with pytest.raises(Fault, match='CONTRACT'):
        asyncio.run(read_tool(s, 'signal', {'year': 2026}))
    s.call_tool.assert_not_awaited()


@pytest.mark.parametrize('content', [None, {'at': '2026-01-01T05:00:00Z', 'track': 's',
                                          'seconds': 55, 'private_id': 'hidden'}])
def test_missing_or_extra_result_fields(content):
    s = session()
    s.call_tool.return_value.structuredContent = content
    with pytest.raises(Fault, match='CONTRACT'):
        asyncio.run(read_tool(s, 'signal', {'year': 2026}))


@pytest.mark.parametrize('schema', [None, {}])
def test_no_output_schema(schema):
    s = session()
    s.list_tools.return_value.tools[0].outputSchema = schema
    with pytest.raises(Fault, match='CONTRACT'):
        asyncio.run(read_tool(s, 'signal', {'year': 2026}))
    s.call_tool.assert_not_awaited()


def test_only_allowed_names():
    s = session()
    s.list_tools.return_value.tools[0].name = 'deliver'  # сервер предлагает, приложение не разрешало
    with pytest.raises(Fault, match='TOOL'):
        asyncio.run(read_tool(s, 'deliver', {'year': 2026}))
    s.call_tool.assert_not_awaited()


def test_stdio_real():
    hit = asyncio.run(rpc('top_track', {'query': {'year': 2026}}, profile='tim'))
    assert (hit.track, hit.plays) == ('m', 52)
