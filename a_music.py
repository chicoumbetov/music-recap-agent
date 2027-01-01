"""A · Честный хит-парад. C · Локальное сопоставление."""
import re
from collections import Counter
from datetime import date, timedelta

from pydantic import field_validator, model_validator

from kit import ALMATY, Echo, Fault, Hit, Play, Signal, YearQuery


class ChartQuery(YearQuery):
    """Год обязателен. Необязательная дата исключения — в том же году."""

    exclude_day: date | None = None

    @field_validator('exclude_day', mode='before')
    @classmethod
    def parse_day(cls, value: object) -> date | None:
        if value is None:
            return None
        if type(value) is date:
            return value
        if isinstance(value, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
            try:
                return date.fromisoformat(value)
            except ValueError:
                raise ValueError('invalid date') from None
        raise ValueError('expected YYYY-MM-DD date')

    @model_validator(mode='after')
    def check_same_year(self):
        if self.exclude_day is not None and self.exclude_day.year != self.year:
            raise ValueError('exclude_day must be in the same year')
        return self


def clean(rows: list[Play], year: int) -> list[Play]:
    """Один id — одно воспроизведение, минимум 30 с, год старта по Алматы."""
    seen: set[str] = set()
    result: list[Play] = []
    for row in rows:
        if row.seconds < 30 or row.at.astimezone(ALMATY).year != year or row.id in seen:
            continue
        seen.add(row.id)
        result.append(row)
    return result


def chart(rows: list[Play], query: ChartQuery) -> Hit:
    """Победитель, число дней и пик. Правила ничьей: SIDE_B.pdf, раздел A3."""
    chosen = clean(rows, query.year)
    if query.exclude_day is not None:
        chosen = [p for p in chosen if p.at.astimezone(ALMATY).date() != query.exclude_day]
    if not chosen:
        raise Fault('NO_DATA')

    by_track: dict[str, list[Play]] = {}
    for row in chosen:
        by_track.setdefault(row.track, []).append(row)

    track = min(by_track, key=lambda t: (-len(by_track[t]), t))
    plays = by_track[track]
    days = Counter(p.at.astimezone(ALMATY).date() for p in plays)
    peak_plays = max(days.values())
    peak_day = min(day for day, count in days.items() if count == peak_plays)
    return Hit(track=track, title=plays[0].title, plays=len(plays), days=len(days),
               peak_day=peak_day, peak_plays=peak_plays)


def match(rows: list[Play], year: int, signal: Signal) -> Echo:
    """Сопоставьте сигнал с личной историей здесь, а не на HTTP-сервере."""
    signal_start = signal.at
    signal_end = signal_start + timedelta(seconds=signal.seconds)
    best: Play | None = None
    best_shared = 0
    for play in clean(rows, year):
        if play.track != signal.track:
            continue
        start = max(play.at, signal_start)
        end = min(play.at + timedelta(seconds=play.seconds), signal_end)
        shared = int((end - start).total_seconds())
        if shared >= 30 and shared > best_shared:
            best, best_shared = play, shared
    if best is None:
        raise Fault('NO_MATCH')
    return Echo(title=best.title, shared_seconds=best_shared)
