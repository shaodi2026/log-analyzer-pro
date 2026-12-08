"""Error-pattern clustering: normalize messages into templates, then count."""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from .parsers import ERROR_LEVELS, LogEntry

_UUID_RE = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
_IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?\b")
_HEX_RE = re.compile(r"\b0x[0-9a-fA-F]+\b|\b[0-9a-fA-F]{16,}\b")
_PATH_RE = re.compile(r"(?:/[\w.\-]+)+/?")
_WIN_PATH_RE = re.compile(r"\b[A-Za-z]:\\(?:[\w.\-]+\\)*[\w.\-]*")
_QUOTED_RE = re.compile(r"'[^']*'|\"[^\"]*\"")
_NUM_RE = re.compile(r"\b\d+(?:\.\d+)?\b")
_WS_RE = re.compile(r"\s+")


def normalize_message(message: str) -> str:
    """Replace variable parts (UUIDs, IPs, hex IDs, paths, quoted strings,
    numbers) with placeholders so equivalent messages share one template."""
    text = str(message)
    text = _UUID_RE.sub("<ID>", text)
    text = _IP_RE.sub("<IP>", text)
    text = _WIN_PATH_RE.sub("<PATH>", text)
    text = _PATH_RE.sub("<PATH>", text)
    text = _HEX_RE.sub("<HEX>", text)
    text = _QUOTED_RE.sub("<STR>", text)
    text = _NUM_RE.sub("<NUM>", text)
    return _WS_RE.sub(" ", text).strip()


@dataclass
class Cluster:
    template: str
    count: int
    examples: list[str] = field(default_factory=list)
    levels: dict = field(default_factory=dict)


def cluster_messages(entries: list[LogEntry], top_n: int = 10,
                     only_errors: bool = False, max_examples: int = 3) -> list[Cluster]:
    counts: Counter = Counter()
    examples: dict[str, list[str]] = defaultdict(list)
    levels: dict[str, Counter] = defaultdict(Counter)
    for entry in entries:
        if only_errors and entry.level.upper() not in ERROR_LEVELS:
            continue
        template = normalize_message(entry.message)
        counts[template] += 1
        levels[template][entry.level.upper()] += 1
        if len(examples[template]) < max_examples and entry.message not in examples[template]:
            examples[template].append(entry.message)
    ranked = counts.most_common(top_n) if top_n and top_n > 0 else counts.most_common()
    # most_common is stable for ties by insertion order; sort ties by template
    # for fully deterministic output.
    ranked = sorted(ranked, key=lambda kv: (-kv[1], kv[0]))
    return [Cluster(template=t, count=c, examples=examples[t], levels=dict(levels[t]))
            for t, c in ranked]


def cluster_errors(entries: list[LogEntry], top_n: int = 10) -> list[Cluster]:
    return cluster_messages(entries, top_n=top_n, only_errors=True)
