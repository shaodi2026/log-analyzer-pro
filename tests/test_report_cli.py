import os
import tempfile
import unittest
from datetime import datetime, timedelta

from log_analyzer.cli import main
from log_analyzer.parsers import LogEntry
from log_analyzer.report import generate_report, generate_text_report


def sample_entries():
    base = datetime(2026, 12, 9, 10, 0, 0)
    entries = [LogEntry(base + timedelta(minutes=i), "INFO", f"Request ok {i}", "") for i in range(6)]
    entries += [LogEntry(base + timedelta(minutes=i), "ERROR", f"Timeout after {i * 100} ms", "") for i in range(4)]
    return entries


class TestReports(unittest.TestCase):
    def test_markdown_report_sections(self):
        report = generate_report(sample_entries(), bad_lines=2)
        self.assertIn("# Log Analysis Report", report)
        self.assertIn("Total entries: 10", report)
        self.assertIn("Bad lines skipped: 2", report)
        self.assertIn("Top Error Patterns", report)
        self.assertIn("Timeout after <NUM> ms", report)
        self.assertIn("Spike Periods", report)

    def test_text_report(self):
        report = generate_text_report(sample_entries())
        self.assertIn("Log Analysis Report", report)
        self.assertIn("ERROR: 4", report)
        self.assertIn("Trend by hour:", report)

    def test_empty_report_does_not_crash(self):
        report = generate_report([])
        self.assertIn("Total entries: 0", report)
        self.assertIn("No error entries found.", report)
        self.assertIn("No spikes detected.", report)


class TestCli(unittest.TestCase):
    def test_cli_writes_report_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            log_path = os.path.join(tmp, "app.log")
            out_path = os.path.join(tmp, "report.md")
            with open(log_path, "w", encoding="utf-8") as fh:
                fh.write("2026-12-09 10:00:00 INFO Started\n")
                fh.write("2026-12-09 10:01:00 ERROR Failed for user 9\n")
                fh.write("2026-12-09 10:02:00 ERROR Failed for user 10\n")
            code = main([log_path, "--output", out_path])
            self.assertEqual(code, 0)
            with open(out_path, encoding="utf-8") as fh:
                content = fh.read()
            self.assertIn("Total entries: 3", content)
            self.assertIn("Failed for user <NUM>", content)

    def test_cli_missing_file_returns_error_code(self):
        self.assertEqual(main(["/nonexistent/path/app.log"]), 2)

    def test_cli_json_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            log_path = os.path.join(tmp, "app.jsonl")
            out_path = os.path.join(tmp, "report.txt")
            with open(log_path, "w", encoding="utf-8") as fh:
                fh.write('{"timestamp": "2026-12-09 10:00:00", "level": "ERROR", "message": "Boom 1"}\n')
                fh.write("{broken line\n")
            code = main([log_path, "--format", "json", "--output-format", "text", "--output", out_path])
            self.assertEqual(code, 0)
            with open(out_path, encoding="utf-8") as fh:
                content = fh.read()
            self.assertIn("Bad lines skipped: 1", content)


if __name__ == "__main__":
    unittest.main()
