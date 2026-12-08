"""Time-window trend statistics: bucket counts and error-rate trends."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime

from .parsers import LogEntry


@dataclass
class Bucket:
    key: str
    start: datetime
    total: int
    errors: int

    @property
    def error_rate(self) -> float:
        return (self.errors / self.total) if self.total else 0.0


def _bucket_start(ts: datetime, granularity: str) -> datetime:
    if granularity == "day":
        return ts.replace(hour=0, minute=0, second=0, microsecond=0)
    if granularity == "minute":
        return ts.replace(second=0, microsecond=0)
    return ts.replace(minute=0, second=0, microsecond=0)  # hour (default)


def _bucket_key(start: datetime, granularity: str) -> str:
    if granularity == "day":
        return start.strftime("%Y-%m-%d")
    if granularity == "minute":
        return start.strftime("%Y-%m-%d %H:%M")
    return start.strftime("%Y-%m-%d %H:00")


def bucket_counts(entries: list[LogEntry], granularity: str = "hour") -> list[Bucket]:
    """Group timestamped entries into hour/day/minute buckets, sorted by time.
    Entries without a timestamp are excluded from buckets."""
    if granularity not in ("hour", "day", "minute"):
        raise ValueError(f"unsupported granularity: {granularity!r} (use hour, day, or minute)")
    totals: Counter = Counter()
    errors: Counter = Counter()
    starts: dict[str, datetime] = {}
    for entry in entries:
        if entry.timestamp is None:
            continue
        start = _bucket_start(entry.timestamp, granularity)
        key = _bucket_key(start, granularity)
        starts[key] = start
        totals[key] += 1
        if entry.is_error:
            errors[key] += 1
    return [Bucket(key=k, start=starts[k], total=totals[k], errors=errors.get(k, 0))
            for k in sorted(starts, key=lambda k: starts[k])]


def level_distribution(entries: list[LogEntry]) -> dict[str, int]:
    counts = Counter(e.level.upper() for e in entries)
    return dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))


def error_rate_trend(entries: list[LogEntry], granularity: str = "hour") -> list[tuple[str, float]]:
    return [(b.key, round(b.error_rate, 4)) for b in bucket_counts(entries, granularity)]
