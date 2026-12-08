import unittest

from log_analyzer.parsers import parse_csv_lines, parse_json_line, parse_lines, parse_text_line, parse_timestamp


class TestTextParser(unittest.TestCase):
    def test_standard_line(self):
        e = parse_text_line("2026-12-09 10:15:30 ERROR Connection failed for user 42")
        self.assertIsNotNone(e)
        self.assertEqual(e.level, "ERROR")
        self.assertEqual(e.message, "Connection failed for user 42")
        self.assertEqual(e.timestamp.hour, 10)
        self.assertTrue(e.is_error)

    def test_bracketed_line(self):
        e = parse_text_line("[2026-12-09 10:15:30] [WARN] Disk almost full")
        self.assertEqual(e.level, "WARN")
        self.assertEqual(e.message, "Disk almost full")

    def test_warning_normalized_to_warn(self):
        e = parse_text_line("2026-12-09 10:15:30 WARNING Slow query")
        self.assertEqual(e.level, "WARN")

    def test_level_only_line(self):
        e = parse_text_line("ERROR: Something broke")
        self.assertEqual(e.level, "ERROR")
        self.assertIsNone(e.timestamp)

    def test_plain_line_fallback_info(self):
        e = parse_text_line("just some output")
        self.assertEqual(e.level, "INFO")
        self.assertEqual(e.message, "just some output")

    def test_empty_line_returns_none(self):
        self.assertIsNone(parse_text_line("   "))


class TestJsonParser(unittest.TestCase):
    def test_json_line(self):
        e = parse_json_line('{"timestamp": "2026-12-09T10:15:30", "level": "ERROR", "message": "Boom 7", "service": "api"}')
        self.assertEqual(e.level, "ERROR")
        self.assertEqual(e.message, "Boom 7")
        self.assertEqual(e.fields["service"], "api")
        self.assertEqual(e.timestamp.minute, 15)

    def test_json_aliases_and_epoch(self):
        e = parse_json_line('{"ts": 1765271730, "severity": "warning", "msg": "Careful"}')
        self.assertEqual(e.level, "WARN")
        self.assertIsNotNone(e.timestamp)

    def test_bad_json_returns_none(self):
        self.assertIsNone(parse_json_line("{not json"))
        self.assertIsNone(parse_json_line("[1, 2, 3]"))
        self.assertIsNone(parse_json_line('{"unrelated": true}'))


class TestCsvParser(unittest.TestCase):
    def test_csv_with_header(self):
        lines = ["timestamp,level,message",
                 "2026-12-09 10:00:00,ERROR,Failed for user 1",
                 "2026-12-09 10:01:00,INFO,OK"]
        entries, bad = parse_csv_lines(lines)
        self.assertEqual(len(entries), 2)
        self.assertEqual(bad, 0)
        self.assertEqual(entries[0].level, "ERROR")

    def test_csv_without_header_and_quoted_commas(self):
        lines = ['2026-12-09 10:00:00,ERROR,"Failed, retrying"']
        entries, bad = parse_csv_lines(lines)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].message, "Failed, retrying")

    def test_csv_bad_row_counted(self):
        lines = ["timestamp,level,message", "2026-12-09 10:00:00,ERROR,"]
        entries, bad = parse_csv_lines(lines)
        self.assertEqual(len(entries), 0)
        self.assertEqual(bad, 1)


class TestParseLines(unittest.TestCase):
    def test_bad_json_lines_counted_not_crash(self):
        lines = ['{"timestamp": "2026-12-09 10:00:00", "level": "INFO", "message": "ok"}',
                 "{broken", "", '{"timestamp": "2026-12-09 10:01:00", "level": "ERROR", "message": "bad"}']
        entries, bad = parse_lines(lines, fmt="json")
        self.assertEqual(len(entries), 2)
        self.assertEqual(bad, 1)

    def test_auto_detects_json_per_line(self):
        lines = ['{"timestamp": "2026-12-09 10:00:00", "level": "ERROR", "message": "x"}',
                 "2026-12-09 10:01:00 INFO plain"]
        entries, bad = parse_lines(lines, fmt="auto")
        self.assertEqual(len(entries), 2)
        self.assertEqual(bad, 0)

    def test_auto_detects_csv(self):
        lines = ["timestamp,level,message", "2026-12-09 10:00:00,INFO,hello"]
        entries, bad = parse_lines(lines, fmt="auto")
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].message, "hello")

    def test_parse_timestamp_formats(self):
        self.assertIsNotNone(parse_timestamp("2026-12-09 10:00:00.123"))
        self.assertIsNotNone(parse_timestamp("2026-12-09T10:00:00Z"))
        self.assertIsNone(parse_timestamp("not a date"))
        self.assertIsNone(parse_timestamp(None))


if __name__ == "__main__":
    unittest.main()
