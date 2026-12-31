"""Общие типы. Вход модели не задаёт профиль, токен или адрес сервера."""
import json
import zoneinfo
from datetime import datetime, date
from pathlib import Path
from typing import Annotated
from zoneinfo import ZoneInfo

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictInt

zoneinfo.reset_tzpath(to=[])  # берём пакет tzdata: в старых ОС Алматы ещё UTC+6
ALMATY = ZoneInfo('Asia/Almaty')
ROOT = Path(__file__).resolve().parent
Year = Annotated[StrictInt, Field(ge=2026, le=2026)]


class Closed(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)


class YearQuery(Closed):
    year: Year


class Play(Closed):
    id: str
    track: str
    title: str
    at: AwareDatetime
    seconds: int = Field(ge=0)


class Hit(Closed):
    track: str
    title: str
    plays: StrictInt = Field(gt=0)
    days: StrictInt = Field(gt=0)
    peak_day: date
    peak_plays: StrictInt = Field(gt=0)


class Signal(Closed):
    track: str
    at: AwareDatetime
    seconds: StrictInt = Field(gt=0, le=600)


class Echo(Closed):
    title: str
    shared_seconds: StrictInt = Field(ge=30)


class Fault(Exception):
    """Только короткий безопасный код, без сырых ошибок SDK."""


def load(profile: str) -> list[Play]:
    if profile not in ('aya', 'tim'):
        raise ValueError('unknown local profile')
    raw = json.loads((ROOT / 'data' / f'{profile}.json').read_text(encoding='utf-8'))
    return [Play.model_validate(row) for row in raw]
