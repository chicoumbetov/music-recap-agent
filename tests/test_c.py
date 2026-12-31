import asyncio
from unittest.mock import AsyncMock

import pytest

from a_music import ChartQuery, chart, match
from c_agent import Context, execute, run, tools
from kit import Fault, Play, Signal, YearQuery, load
from model import Call, Tape


@pytest.mark.parametrize('seconds, expected', [(29, None), (30, 30), (40, 40)])
def test_intersection(seconds, expected):
    sig = Signal(track='t', at='2026-03-21T23:59:10Z', seconds=40)
    p = Play(id='a', track='t', title='T', at='2026-03-21T23:59:00Z', seconds=seconds+10)
    if expected is None:
        with pytest.raises(Fault, match='NO_MATCH'):
            match([p], 2026, sig)
    else:
        assert match([p], 2026, sig).shared_seconds == expected


def test_best_single_interval():
    sig = Signal(track='t', at='2026-03-21T23:59:00Z', seconds=100)
    rows = [Play(id=str(i), track=t, title=t, at=f'2026-03-21T{at}Z', seconds=s) for i, (t, at, s) in
            enumerate([('t', '23:58:50', 45), ('t', '23:59:36', 50), ('other', '23:59:00', 100)])]
    assert match(rows, 2026, sig).shared_seconds == 50


def test_match_uses_only_requested_year():
    # Старт за секунду до 2026 года в Алматы: общие секунды есть, но включение не из этого года.
    sig = Signal(track='t', at='2025-12-31T18:59:30Z', seconds=90)
    p = Play(id='a', track='t', title='T', at='2025-12-31T18:59:59Z', seconds=61)
    with pytest.raises(Fault, match='NO_MATCH'):
        match([p], 2026, sig)


def test_public_tools():
    basic = tools(Context('aya'))
    assert [t['function']['name'] for t in basic] == ['chart']
    assert basic[0]['function']['parameters'] == ChartQuery.model_json_schema()
    catalog = {t['function']['name']: t['function']['parameters'] for t in tools(Context('aya', True))}
    assert catalog == {'chart': ChartQuery.model_json_schema(), 'echo': YearQuery.model_json_schema()}


@pytest.mark.parametrize('name, args, code', [
    ('chart', '{', 'ARGS'), ('chart', '{"year": "2026"}', 'ARGS'),
    ('chart', '{"year":2026, "profile":"tim"}', 'ARGS'), ('deliver', '{}', 'UNKNOWN'),
    ('echo', '{"year":2026}', 'DENIED')])
def test_no_io(name, args, code):
    spy = AsyncMock()
    result = asyncio.run(execute(Call('1', name, args), Context('aya'), spy))
    assert result == {'ok': False, 'code': code}
    spy.assert_not_awaited()


@pytest.mark.parametrize('args', [
    '{', '{"year":"2026"}', '{"year":2025}', '{"year":2026,"profile":"tim"}',
    '{"year":2026,"token":"demo-duo"}', '{"year":2026,"approved":true}',
])
def test_consent_does_not_bypass_validation(args):
    spy = AsyncMock()
    result = asyncio.run(execute(Call('1', 'echo', args), Context('aya', True, 'test-only'), spy))
    assert result == {'ok': False, 'code': 'ARGS'}
    spy.assert_not_awaited()


def test_replay():
    requests = []

    async def invoke(name, args, *, profile=None, token=None):
        if name == 'top_track':
            assert profile == 'aya' and token is None
            requests.append(args)
            return chart(load(profile), ChartQuery.model_validate(args['query']))
        assert name == 'signal' and args == {'year': 2026}
        assert token == 'test-only' and profile is None
        return Signal(track='s', at='2026-12-31T18:59:11Z', seconds=44)
    steps = asyncio.run(run(Tape(), Context('aya', True, 'test-only'), invoke))
    assert [s.call.id for s in steps] == ['intro', 'hit', 'remix', 'duet']
    assert steps[0].result == {'ok': False, 'code': 'ARGS'}
    first, remix = requests
    assert first in ({'query': {'year': 2026}}, {'query': {'year': 2026, 'exclude_day': None}})
    hit = steps[1].result['data']
    assert (hit['track'], hit['plays'], hit['peak_day']) == ('d', 43, '2026-02-14')
    assert remix == {'query': {'year': 2026, 'exclude_day': hit['peak_day']}}
    second = steps[2].result['data']
    assert (second['track'], second['plays']) == ('s', 37)
    assert steps[-1].result == {'ok': True, 'data': {'title': 'Түнгі самал', 'shared_seconds': 44}}
    assert 'test-only' not in repr(steps)


def test_scope_not_retried():
    spy = AsyncMock(side_effect=Fault('SCOPE'))
    result = asyncio.run(execute(Call('1', 'echo', '{"year":2026}'), Context('tim', True), spy))
    assert result == {'ok': False, 'code': 'SCOPE'}
    spy.assert_awaited_once()


def test_loop_budget():
    class Endless:
        async def next(self, tools, history):
            assert len(history) < 6
            return Call(str(len(history)), 'deliver', '{}')
    assert len(asyncio.run(run(Endless(), Context('tim')))) == 6


def test_duplicate_id():
    class Broken:
        async def next(self, tools, history):
            assert len(history) < 2
            return Call('same', 'echo', '{"year":2026}')
    spy = AsyncMock(side_effect=Fault('SCOPE'))
    with pytest.raises(Fault, match='DUPLICATE_ID'):
        asyncio.run(run(Broken(), Context('tim', True, 'test-only'), spy))
    spy.assert_awaited_once()
