"""Anomaly spike detection: sliding-window baseline vs current window."""
from __future__ import annotations

from dataclasses import dataclass

from .parsers import LogEntry
from .trends import Bucket, bucket_counts


@dataclass
class Spike:
    bucket: str
    count: int
    baseline: float
    multiplier: float
    metric: str  # "errors" or "total"


def detect_spikes_in_buckets(buckets: list[Bucket], window: int = 3,
                             threshold_multiplier: float = 3.0, min_count: int = 5,
                             metric: str = "errors") -> list[Spike]:
    """Flag buckets whose count is >= threshold_multiplier x the mean of the
    previous `window` buckets, and at least `min_count` in absolute terms.
    A zero baseline with count >= min_count counts as a spike (multiplier
    reported as float(count))."""
    if window < 1:
        raise ValueError("window must be >= 1")
    if threshold_multiplier <= 0:
        raise ValueError("threshold_multiplier must be > 0")
    values = [b.errors if metric == "errors" else b.total for b in buckets]
    spikes: list[Spike] = []
    for i, bucket in enumerate(buckets):
        if i == 0:
            continue  # no baseline yet
        prev = values[max(0, i - window):i]
        baseline = sum(prev) / len(prev)
        current = values[i]
        if current < min_count:
            continue
        if baseline == 0:
            spikes.append(Spike(bucket=bucket.key, count=current, baseline=0.0,
                                multiplier=float(current), metric=metric))
        elif current >= baseline * threshold_multiplier:
            spikes.append(Spike(bucket=bucket.key, count=current, baseline=round(baseline, 2),
                                multiplier=round(current / baseline, 2), metric=metric))
    return spikes


def detect_spikes(entries: list[LogEntry], granularity: str = "hour", window: int = 3,
                  threshold_multiplier: float = 3.0, min_count: int = 5,
                  metric: str = "errors") -> list[Spike]:
    buckets = bucket_counts(entries, granularity=granularity)
    return detect_spikes_in_buckets(buckets, window=window,
                                    threshold_multiplier=threshold_multiplier,
                                    min_count=min_count, metric=metric)
