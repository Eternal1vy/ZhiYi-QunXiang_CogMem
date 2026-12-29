"""Injectable clocks.

Simulated weeks must be runnable in milliseconds, so every time-dependent
mechanism receives a Clock instead of calling datetime.now().
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Protocol


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def ensure_aware(dt: datetime) -> datetime:
    """Interpret naive datetimes as UTC; keep aware ones unchanged."""

    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class Clock(Protocol):
    def now(self) -> datetime: ...


class SystemClock:
    def now(self) -> datetime:
        return utcnow()


class ManualClock:
    """Deterministic clock for experiments and tests."""

    def __init__(self, start: datetime | None = None) -> None:
        self._now = ensure_aware(start or utcnow())
        self._start = self._now

    def now(self) -> datetime:
        return self._now

    def set(self, when: datetime) -> datetime:
        self._now = ensure_aware(when)
        return self._now

    def advance(self, *, days: float = 0.0, seconds: float = 0.0, hours: float = 0.0) -> datetime:
        self._now = self._now + timedelta(days=days, seconds=seconds, hours=hours)
        return self._now

    @property
    def elapsed_days(self) -> float:
        return (self._now - self._start).total_seconds() / 86_400.0
