"""Multi-format log parsing: plain text, JSON lines, and CSV.

Bad lines are counted, never raise: a single malformed line must not
crash an analysis run over a large log file.
"""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

LEVELS = ("TRACE", "DEBUG", "INFO", "WARN", "WARNING", "ERROR", "CRITICAL", "FATAL")
ERROR_LEVELS = {"ERROR", "CRITICAL", "FATAL"}

_TS_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M:%S.%f",
    "%Y/%m/%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M:%S.%f",
    "%Y-%m-%d",
)

_TEXT_RE = re.compile(
    r"^\[?(?P<ts>\d{4}[-/]\d{2}[-/]\d{2}[ T]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)\]?"
    r"\s*[\[\(]?(?P<level>TRACE|DEBUG|INFO|WARN|WARNING|ERROR|CRITICAL|FATAL)[\]\)]?\s*[:\-]?\s*(?P<msg>.*)$",
    re.IGNORECASE,
)
_LEVEL_ONLY_RE = re.compile(
    r"^\[?(?P<level>TRACE|DEBUG|INFO|WARN|WARNING|ERROR|CRITICAL|FATAL)[\]\)]?\s*[:\-]\s*(?P<msg>.*)$",
    re.IGNORECASE,
)
_TS_ONLY_RE = re.compile(
    r"^\[?(?P<ts>\d{4}[-/]\d{2}[-/]\d{2}[ T]\d{2}:\d{2}:\d{2}(?:\.\d+)?)\]?\s+(?P<msg>.*)$"
)


@dataclass
class LogEntry:
    timestamp: datetime | None
    level: str
    message: str
    raw: str
    fields: dict = field(default_factory=dict)

    @property
    def is_error(self) -> bool:
        return self.level.upper() in ERROR_LEVELS


def parse_timestamp(value) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(float(value), tz=timezone.utc).replace(tzinfo=None)
        except (OverflowError, OSError, ValueError):
            return None
    text = str(value).strip()
    if not text:
        return None
    # ISO-8601 via fromisoformat first (handles offsets and fractional seconds)
    iso = text.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(iso)
        return dt.replace(tzinfo=None) if dt.tzinfo else dt
    except ValueError:
        dt = None  # fall through to the explicit format list below
    for fmt in _TS_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def _normalize_level(value) -> str:
    level = str(value or "INFO").strip().upper()
    if level == "WARNING":
        return "WARN"
    return level if level in LEVELS else "INFO"


def parse_text_line(line: str) -> LogEntry | None:
    raw = line.rstrip("\n")
    if not raw.strip():
        return None
    m = _TEXT_RE.match(raw.strip())
    if m:
        return LogEntry(
            timestamp=parse_timestamp(m.group("ts")),
            level=_normalize_level(m.group("level")),
            message=m.group("msg").strip(),
            raw=raw,
        )
    m = _LEVEL_ONLY_RE.match(raw.strip())
    if m:
        return LogEntry(timestamp=None, level=_normalize_level(m.group("level")),
                        message=m.group("msg").strip(), raw=raw)
    m = _TS_ONLY_RE.match(raw.strip())
    if m:
        return LogEntry(timestamp=parse_timestamp(m.group("ts")), level="INFO",
                        message=m.group("msg").strip(), raw=raw)
    # Fallback: treat any non-empty line as an INFO message so nothing is lost.
    return LogEntry(timestamp=None, level="INFO", message=raw.strip(), raw=raw)


def parse_json_line(line: str) -> LogEntry | None:
    raw = line.rstrip("\n")
    if not raw.strip():
        return None
    try:
        obj = json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        return None
    if not isinstance(obj, dict):
        return None
    ts_val = obj.get("timestamp", obj.get("ts", obj.get("time", obj.get("datetime"))))
    level = obj.get("level", obj.get("severity", obj.get("lvl", "INFO")))
    message = obj.get("message", obj.get("msg", obj.get("event", "")))
    if message == "" and not ts_val:
        # A JSON object with neither message nor timestamp is not a log line.
        return None
    return LogEntry(
        timestamp=parse_timestamp(ts_val),
        level=_normalize_level(level),
        message=str(message),
        raw=raw,
        fields={k: v for k, v in obj.items() if k not in ("timestamp", "ts", "time", "level", "message", "msg")},
    )


def parse_csv_lines(lines) -> tuple[list[LogEntry], int]:
    """Parse CSV logs. Supports a header row naming timestamp/level/message
    columns (also ts/time/msg aliases) or a bare 3-column layout."""
    entries: list[LogEntry] = []
    bad = 0
    text = "".join(l if l.endswith("\n") else l + "\n" for l in lines)
    reader = csv.reader(io.StringIO(text))
    rows = [r for r in reader]
    if not rows:
        return entries, 0
    header = [c.strip().lower() for c in rows[0]]
    aliases = {"timestamp": "timestamp", "ts": "timestamp", "time": "timestamp", "datetime": "timestamp",
               "level": "level", "severity": "level", "lvl": "level",
               "message": "message", "msg": "message", "event": "message"}
    colmap: dict[str, int] = {}
    has_header = False
    for idx, name in enumerate(header):
        if name in aliases:
            colmap[aliases[name]] = idx
            has_header = True
    start = 1 if has_header else 0
    if not has_header:
        colmap = {"timestamp": 0, "level": 1, "message": 2}
    for row in rows[start:]:
        if not row or all(not c.strip() for c in row):
            continue
        try:
            def cell(key, default=""):
                i = colmap.get(key)
                return row[i].strip() if i is not None and i < len(row) else default
            message = cell("message")
            if not message and len(row) >= 3:
                message = row[-1].strip()
            if not message:
                bad += 1
                continue
            entries.append(LogEntry(
                timestamp=parse_timestamp(cell("timestamp")),
                level=_normalize_level(cell("level", "INFO")),
                message=message,
                raw=",".join(row),
            ))
        except Exception:
            bad += 1
    return entries, bad


def detect_format(line: str) -> str:
    s = line.strip()
    if s.startswith("{"):
        return "json"
    if s.count(",") >= 2 and _TEXT_RE.match(s) is None:
        return "csv"
    return "text"


def parse_lines(lines, fmt: str = "auto") -> tuple[list[LogEntry], int]:
    """Parse an iterable of lines. Returns (entries, bad_line_count).

    fmt: 'auto' (per-line detection), 'text', 'json', or 'csv'.
    Empty lines are skipped and not counted as bad.
    """
    lines = list(lines)
    if fmt == "csv":
        return parse_csv_lines(lines)
    entries: list[LogEntry] = []
    bad = 0
    # CSV in auto mode needs the whole stream (header handling).
    if fmt == "auto":
        nonempty = [l for l in lines if l.strip()]
        if nonempty and detect_format(nonempty[0]) == "csv":
            return parse_csv_lines(lines)
    for line in lines:
        if not line.strip():
            continue
        try:
            if fmt == "json" or (fmt == "auto" and line.strip().startswith("{")):
                entry = parse_json_line(line)
            else:
                entry = parse_text_line(line)
        except Exception:
            entry = None
        if entry is None:
            bad += 1
        else:
            entries.append(entry)
    return entries, bad


def parse_file(path, fmt: str = "auto", encoding: str = "utf-8") -> tuple[list[LogEntry], int]:
    with open(path, encoding=encoding, errors="replace") as fh:
        return parse_lines(fh.readlines(), fmt=fmt)
