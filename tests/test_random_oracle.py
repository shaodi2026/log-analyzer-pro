"""Randomized oracle tests: compare library results against independent
brute-force references on seeded random log sets (reproducible)."""
import random
import re
import unittest
from collections import Counter
from datetime import datetime, timedelta

from log_analyzer.cluster import cluster_errors, cluster_messages, normalize_message
from log_analyzer.parsers import LogEntry, parse_lines
from log_analyzer.spike import detect_spikes_in_buckets
from log_analyzer.trends import bucket_counts, level_distribution

SEED = 20261209

TEMPLATES = [
    "Database timeout after {n} ms",
    "User {n} login failed from 10.0.0.{n}",
    "Wrote {n} bytes to /data/files/f{n}.bin",
    "Request {n} handled in {n} ms",
    "Cache miss for key {n}",
]
LEVELS = ["INFO", "INFO", "INFO", "WARN", "ERROR", "ERROR", "CRITICAL"]


def random_entries(rng: random.Random, count: int) -> list[LogEntry]:
    base = datetime(2026, 12, 9, 0, 0, 0)
    entries = []
    for _ in range(count):
        ts = base + timedelta(hours=rng.randrange(0, 48), minutes=rng.randrange(0, 60),
                              seconds=rng.randrange(0, 60))
        template = rng.choice(TEMPLATES)
        message = template.format(n=rng.randrange(1, 100000))
        level = rng.choice(LEVELS)
        entries.append(LogEntry(timestamp=ts, level=level, message=message, raw=message))
    return entries


def brute_normalize(message: str) -> str:
    # Independent, deliberately naive reference implementation.
    text = re.sub(r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?\b", "<IP>", message)
    text = re.sub(r"(?:/[\w.\-]+)+/?", "<PATH>", text)
    text = re.sub(r"\b\d+(?:\.\d+)?\b", "<NUM>", text)
    return re.sub(r"\s+", " ", text).strip()


class TestRandomOracle(unittest.TestCase):
    def test_cluster_counts_match_brute_force(self):
        rng = random.Random(SEED)
        entries = random_entries(rng, 600)
        expected = Counter(brute_normalize(e.message) for e in entries)
        got = {c.template: c.count for c in cluster_messages(entries, top_n=0)}
        self.assertEqual(got, dict(expected))
        self.assertEqual(sum(got.values()), len(entries))

    def test_error_cluster_counts_match_brute_force(self):
        rng = random.Random(SEED + 1)
        entries = random_entries(rng, 600)
        expected = Counter(brute_normalize(e.message) for e in entries
                           if e.level in ("ERROR", "CRITICAL", "FATAL"))
        got = {c.template: c.count for c in cluster_errors(entries, top_n=0)}
        self.assertEqual(got, dict(expected))

    def test_normalize_matches_reference_on_random_messages(self):
        rng = random.Random(SEED + 2)
        for _ in range(300):
            template = rng.choice(TEMPLATES)
            message = template.format(n=rng.randrange(1, 99999))
            self.assertEqual(normalize_message(message), brute_normalize(message))

    def test_hourly_buckets_match_brute_force(self):
        rng = random.Random(SEED + 3)
        entries = random_entries(rng, 800)
        expected_total = Counter()
        expected_errors = Counter()
        for e in entries:
            key = e.timestamp.strftime("%Y-%m-%d %H:00")
            expected_total[key] += 1
            if e.level in ("ERROR", "CRITICAL", "FATAL"):
                expected_errors[key] += 1
        buckets = bucket_counts(entries, "hour")
        self.assertEqual({b.key: b.total for b in buckets}, dict(expected_total))
        self.assertEqual({b.key: b.errors for b in buckets},
                         {k: expected_errors.get(k, 0) for k in expected_total})
        self.assertEqual([b.key for b in buckets], sorted(expected_total))

    def test_daily_buckets_and_levels_match_brute_force(self):
        rng = random.Random(SEED + 4)
        entries = random_entries(rng, 500)
        expected_daily = Counter(e.timestamp.strftime("%Y-%m-%d") for e in entries)
        buckets = bucket_counts(entries, "day")
        self.assertEqual({b.key: b.total for b in buckets}, dict(expected_daily))
        self.assertEqual(level_distribution(entries), dict(Counter(e.level for e in entries)))

    def test_spikes_match_brute_force(self):
        rng = random.Random(SEED + 5)
        entries = random_entries(rng, 1000)
        # Inject a clear spike in one hour.
        spike_hour = datetime(2026, 12, 10, 5, 0, 0)
        entries += [LogEntry(spike_hour + timedelta(minutes=i % 60), "ERROR",
                             "Database timeout after 9000 ms", "") for i in range(120)]
        buckets = bucket_counts(entries, "hour")
        window, mult, min_count = 3, 3.0, 5
        values = [b.errors for b in buckets]
        expected_keys = []
        for i in range(1, len(buckets)):
            prev = values[max(0, i - window):i]
            baseline = sum(prev) / len(prev)
            cur = values[i]
            if cur >= min_count and (baseline == 0 or cur >= baseline * mult):
                expected_keys.append(buckets[i].key)
        got = detect_spikes_in_buckets(buckets, window=window, threshold_multiplier=mult, min_count=min_count)
        self.assertEqual([s.bucket for s in got], expected_keys)
        self.assertIn("2026-12-10 05:00", expected_keys)

    def test_random_text_roundtrip(self):
        rng = random.Random(SEED + 6)
        entries = random_entries(rng, 200)
        lines = [f"{e.timestamp.strftime('%Y-%m-%d %H:%M:%S')} {e.level} {e.message}" for e in entries]
        parsed, bad = parse_lines(lines, fmt="text")
        self.assertEqual(bad, 0)
        self.assertEqual(len(parsed), len(entries))
        self.assertEqual([p.level for p in parsed], [e.level for e in entries])
        self.assertEqual([p.message for p in parsed], [e.message for e in entries])


if __name__ == "__main__":
    unittest.main()
