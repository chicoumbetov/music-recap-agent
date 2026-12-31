"""A · Честный хит-парад. C · Локальное сопоставление."""
from collections import Counter
from datetime import date, timedelta

from pydantic import field_validator, model_validator

from kit import ALMATY, Echo, Fault, Hit, Play, Signal, YearQuery


class ChartQuery(YearQuery):
    """Год обязателен. Необязательная дата исключения — в том же году."""
    # TODO A1 · см. SIDE_B.pdf, раздел A1
    pass


def clean(rows: list[Play], year: int) -> list[Play]:
    """Один id — одно воспроизведение, минимум 30 с, год старта по Алматы."""
    # TODO A2 · см. SIDE_B.pdf, раздел A2
    raise NotImplementedError("A2")


def chart(rows: list[Play], query: ChartQuery) -> Hit:
    """Победитель, число дней и пик. Правила ничьей: SIDE_B.pdf, раздел A3."""
    # TODO A3 · см. SIDE_B.pdf, раздел A3
    raise NotImplementedError("A3")


def match(rows: list[Play], year: int, signal: Signal) -> Echo:
    """Сопоставьте сигнал с личной историей здесь, а не на HTTP-сервере."""
    # TODO C1 · см. SIDE_B.pdf, раздел C1
    raise NotImplementedError("C1")
