from datetime import date
import pytest
from pydantic import ValidationError

from a_music import ChartQuery, chart, clean
from kit import Fault, Play, load


@pytest.mark.parametrize('extra', [dict(year='2026'), dict(year=True), dict(year=2025), dict(year=2026.0),
    dict(exclude_day='2026-02-29'), dict(exclude_day='2025-12-31'), dict(exclude_day=1767225600),
    dict(profile='tim'), dict(approved=True), dict(exclude_day='20261130')])
def test_invalid(extra):
    with pytest.raises(ValidationError):
        ChartQuery.model_validate({'year': 2026} | extra)


@pytest.mark.parametrize('day', [None, date(2026, 12, 31)])
def test_optional_day(day):
    assert ChartQuery(year=2026, exclude_day=day).exclude_day == day


def test_schema():
    schema = ChartQuery.model_json_schema()
    assert schema['additionalProperties'] is False
    assert schema['required'] == ['year']
    assert set(schema['properties']) == {'year', 'exclude_day'}
    assert ChartQuery(year=2026, exclude_day='2026-01-01').exclude_day == date(2026, 1, 1)


def p(i, at, seconds=30, t='s'):
    title = {'a': 'Яблоко', 'z': 'Арбуз'}.get(t, 'Самал')  # порядок названий обратный порядку track
    return Play(id=str(i), track=t, title=title, at=at, seconds=seconds)


def test_boundary():
    start = p(1, '2025-12-31T19:00:00Z')
    rows = [start, start, p(2, '2025-12-31T18:59:59Z'), p(3, '2026-12-31T18:59:59Z'),
            p(4, '2026-12-31T19:00:00Z'), p(5, '2026-02-01T12:00:00Z', 29)]
    original = rows.copy()
    assert sorted(p.id for p in clean(rows, 2026)) == ['1', '3']
    assert rows == original


def test_tie_and_peak():
    dates = ['2026-03-04T00:59:00Z', '2026-03-02T20:40:00Z']
    rows = [p(i, d, t=t) for i, (d, t) in enumerate((d, t) for d in dates for t in ('z', 'a'))]
    hit = chart(rows, ChartQuery(year=2026))
    assert (hit.track, hit.days, hit.peak_day) == ('a', 2, date(2026, 3, 3))


def test_aya():
    rows = load('aya')
    hit = chart(rows, ChartQuery(year=2026))
    assert (hit.plays, hit.peak_plays, hit.days) == (43, 41, 3)
    remix = chart(rows, ChartQuery(year=2026, exclude_day=hit.peak_day))
    assert (remix.plays, remix.days) == (37, 37)
    assert hit.track != remix.track


def test_day_is_excluded_for_every_track():
    # 4a + 3b в первый день, 2z во второй. Без первого дня не остаётся ни a, ни b.
    rows = [p(i, f'2026-03-0{d}T06:00:00Z', t=t) for i, (t, d) in enumerate(zip('aaaabbbzz', [1]*7 + [2]*2))]
    assert chart(rows, ChartQuery(year=2026)).track == 'a'
    remix = chart(rows, ChartQuery(year=2026, exclude_day='2026-03-01'))
    assert (remix.track, remix.plays) == ('z', 2)


def test_exclusion_can_empty_a_local_day():
    rows = [p(1, '2026-03-02T19:00:00Z'), p(2, '2026-03-03T18:59:59Z')]
    with pytest.raises(Fault, match='NO_DATA'):
        chart(rows, ChartQuery(year=2026, exclude_day='2026-03-03'))


def test_no_data():
    with pytest.raises(Fault, match='NO_DATA'):
        chart([], ChartQuery(year=2026))
