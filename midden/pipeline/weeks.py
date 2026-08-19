from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta


@dataclass(frozen=True, slots=True)
class Week:
    start: str
    end: str

    def contains(self, timestamp: str) -> bool:
        return self.start <= timestamp[:10] <= self.end


def _as_date(timestamp: str) -> date:
    return date.fromisoformat(timestamp[:10])


def week_of(timestamp: str) -> Week:
    day = _as_date(timestamp)
    monday = day - timedelta(days=day.weekday())
    sunday = monday + timedelta(days=6)
    return Week(start=monday.isoformat(), end=sunday.isoformat())


def current_week(now: datetime | None = None) -> Week:
    moment = now or datetime.now(UTC)
    return week_of(moment.date().isoformat())
