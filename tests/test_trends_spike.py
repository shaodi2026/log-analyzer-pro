import unittest
from datetime import datetime, timedelta

from log_analyzer.parsers import LogEntry
from log_analyzer.spike import detect_spikes, detect_spikes_in_buckets
from log_analyzer.trends import bucket_counts, error_rate_trend, level_distribution


def entry(ts, level="INFO", message="msg"):
    return LogEntry(timestamp=ts, level=level, message=message, raw=message)


class TestTrends(unittest.TestCase):
    def setUp(self):
        base = datetime(2026, 12, 9, 10, 0, 0)
        self.entries = (
            [entry(base + timedelta(minutes=i), "INFO") for i in range(4)]
            + [entry(base + timedelta(minutes=10), "ERROR")]
            + [entry(base + timedelta(hours=1, minutes=i), "ERROR") for i in range(3)]
            + [entry(base + timedelta(hours=1, minutes=30), "INFO")]
            + [entry(None, "ERROR", "no timestamp")]
        )

    def test_hourly_buckets(self):
        buckets = bucket_counts(self.entries, "hour")
        self.assertEqual(len(buckets), 2)
        self.assertEqual(buckets[0].key, "2026-12-09 10:00")
        self.assertEqual(buckets[0].total, 5)
        self.assertEqual(buckets[0].errors, 1)
        self.assertAlmostEqual(buckets[0].error_rate, 0.2)
        self.assertEqual(buckets[1].errors, 3)

    def test_daily_buckets(self):
        buckets = bucket_counts(self.entries, "day")
        self.assertEqual(len(buckets), 1)
        self.assertEqual(buckets[0].total, 9)
        self.assertEqual(buckets[0].errors, 4)

    def test_untimestamped_excluded_from_buckets_but_counted_in_levels(self):
        levels = level_distribution(self.entries)
        self.assertEqual(levels["ERROR"], 5)
        self.assertEqual(levels["INFO"], 5)

    def test_error_rate_trend(self):
        trend = error_rate_trend(self.entries, "hour")
        self.assertEqual(trend[0], ("2026-12-09 10:00", 0.2))
        self.assertEqual(trend[1], ("2026-12-09 11:00", 0.75))

    def test_invalid_granularity_raises(self):
        with self.assertRaises(ValueError):
            bucket_counts(self.entries, "week")


class TestSpikes(unittest.TestCase):
    def _entries(self):
        base = datetime(2026, 12, 9, 8, 0, 0)
        entries = []
        for h in range(3):  # quiet hours: 1 error each
            entries.append(entry(base + timedelta(hours=h), "ERROR", "rare"))
            entries += [entry(base + timedelta(hours=h, minutes=i + 1), "INFO") for i in range(5)]
        for i in range(20):  # spike hour
            entries.append(entry(base + timedelta(hours=3, minutes=i), "ERROR", "flood"))
        entries.append(entry(base + timedelta(hours=4), "ERROR", "rare"))
        return entries

    def test_detects_spike(self):
        spikes = detect_spikes(self._entries(), granularity="hour")
        self.assertEqual(len(spikes), 1)
        self.assertEqual(spikes[0].bucket, "2026-12-09 11:00")
        self.assertEqual(spikes[0].count, 20)
        self.assertGreaterEqual(spikes[0].multiplier, 3.0)

    def test_min_count_filters_small_jumps(self):
        base = datetime(2026, 12, 9, 8, 0, 0)
        entries = [entry(base, "ERROR")] + [entry(base + timedelta(hours=1, minutes=i), "ERROR") for i in range(3)]
        spikes = detect_spikes(entries, min_count=5)
        self.assertEqual(spikes, [])

    def test_zero_baseline_spike(self):
        base = datetime(2026, 12, 9, 8, 0, 0)
        entries = [entry(base + timedelta(minutes=i), "INFO") for i in range(3)]
        entries += [entry(base + timedelta(hours=1, minutes=i), "ERROR") for i in range(8)]
        spikes = detect_spikes(entries)
        self.assertEqual(len(spikes), 1)
        self.assertEqual(spikes[0].baseline, 0.0)

    def test_invalid_window_raises(self):
        with self.assertRaises(ValueError):
            detect_spikes_in_buckets([], window=0)

    def test_first_bucket_never_spike(self):
        base = datetime(2026, 12, 9, 8, 0, 0)
        entries = [entry(base + timedelta(minutes=i), "ERROR") for i in range(50)]
        self.assertEqual(detect_spikes(entries), [])


if __name__ == "__main__":
    unittest.main()
