import unittest
from datetime import datetime

from log_analyzer.cluster import cluster_errors, cluster_messages, normalize_message
from log_analyzer.parsers import LogEntry


def entry(level, message):
    return LogEntry(timestamp=datetime(2026, 12, 9, 10, 0, 0), level=level, message=message, raw=message)


class TestNormalize(unittest.TestCase):
    def test_numbers_become_placeholder(self):
        self.assertEqual(normalize_message("Timeout after 3000 ms for user 42"),
                         "Timeout after <NUM> ms for user <NUM>")

    def test_uuid_ip_and_path(self):
        msg = "Request 550e8400-e29b-41d4-a716-446655440000 from 10.0.0.5:8080 failed reading /var/log/app.log"
        out = normalize_message(msg)
        self.assertIn("<ID>", out)
        self.assertIn("<IP>", out)
        self.assertIn("<PATH>", out)

    def test_quoted_strings_and_hex(self):
        out = normalize_message("Key 'abc123' missing at 0xDEADBEEF")
        self.assertIn("<STR>", out)
        self.assertIn("<HEX>", out)

    def test_same_template_for_variable_parts(self):
        a = normalize_message("Connection to 10.0.0.1 failed after 100 ms")
        b = normalize_message("Connection to 192.168.1.9 failed after 2500 ms")
        self.assertEqual(a, b)


class TestClustering(unittest.TestCase):
    def test_counts_and_top_n(self):
        entries = [entry("ERROR", f"Timeout after {i * 100} ms") for i in range(5)]
        entries += [entry("ERROR", "Disk full on /dev/sda1")] * 2
        entries += [entry("INFO", "All good")]
        clusters = cluster_errors(entries, top_n=10)
        self.assertEqual(len(clusters), 2)
        self.assertEqual(clusters[0].count, 5)
        self.assertEqual(clusters[0].template, "Timeout after <NUM> ms")
        self.assertEqual(clusters[1].count, 2)

    def test_top_n_limits_results(self):
        entries = [entry("ERROR", f"Error type {chr(65 + i)} happened") for i in range(6)]
        # Each message differs by a letter, so 6 distinct templates.
        clusters = cluster_errors(entries, top_n=3)
        self.assertEqual(len(clusters), 3)

    def test_cluster_all_messages_includes_info(self):
        entries = [entry("INFO", "Started worker 1"), entry("INFO", "Started worker 2"),
                   entry("ERROR", "Boom")]
        clusters = cluster_messages(entries)
        self.assertEqual(clusters[0].template, "Started worker <NUM>")
        self.assertEqual(clusters[0].count, 2)
        self.assertEqual(clusters[0].levels, {"INFO": 2})

    def test_examples_capped(self):
        entries = [entry("ERROR", f"Fail {i}") for i in range(10)]
        clusters = cluster_errors(entries)
        self.assertLessEqual(len(clusters[0].examples), 3)

    def test_empty_input(self):
        self.assertEqual(cluster_errors([]), [])


if __name__ == "__main__":
    unittest.main()
