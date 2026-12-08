"""Analysis report generation (Markdown and plain text)."""
from __future__ import annotations

from .cluster import cluster_errors, cluster_messages
from .parsers import LogEntry
from .spike import detect_spikes_in_buckets
from .trends import bucket_counts, level_distribution


def _collect(entries, bad_lines, top_n, granularity, window, threshold_multiplier, min_count):
    levels = level_distribution(entries)
    total = len(entries)
    error_total = sum(c for lvl, c in levels.items() if lvl in ("ERROR", "CRITICAL", "FATAL"))
    top_errors = cluster_errors(entries, top_n=top_n)
    top_all = cluster_messages(entries, top_n=top_n)
    buckets = bucket_counts(entries, granularity=granularity)
    spikes = detect_spikes_in_buckets(buckets, window=window,
                                       threshold_multiplier=threshold_multiplier,
                                       min_count=min_count)
    return {
        "levels": levels, "total": total, "error_total": error_total,
        "bad_lines": bad_lines, "top_errors": top_errors, "top_all": top_all,
        "buckets": buckets, "spikes": spikes, "granularity": granularity,
    }


def generate_report(entries: list[LogEntry], bad_lines: int = 0, top_n: int = 10,
                    granularity: str = "hour", window: int = 3,
                    threshold_multiplier: float = 3.0, min_count: int = 5) -> str:
    d = _collect(entries, bad_lines, top_n, granularity, window, threshold_multiplier, min_count)
    rate = (d["error_total"] / d["total"] * 100) if d["total"] else 0.0
    lines = [
        "# Log Analysis Report",
        "",
        "## Overview",
        "",
        f"- Total entries: {d['total']}",
        f"- Bad lines skipped: {d['bad_lines']}",
        f"- Error entries: {d['error_total']} ({rate:.1f}%)",
        "",
        "## Level Distribution",
        "",
        "| Level | Count |",
        "|---|---|",
    ]
    for lvl, count in d["levels"].items():
        lines.append(f"| {lvl} | {count} |")
    lines += ["", "## Top Error Patterns", ""]
    if d["top_errors"]:
        lines += ["| Count | Pattern | Example |", "|---|---|---|"]
        for c in d["top_errors"]:
            example = c.examples[0].replace("|", "\\|") if c.examples else ""
            lines.append(f"| {c.count} | {c.template} | {example} |")
    else:
        lines.append("No error entries found.")
    lines += ["", f"## Trend by {granularity.capitalize()}", ""]
    if d["buckets"]:
        lines += ["| Bucket | Total | Errors | Error Rate |", "|---|---|---|---|"]
        for b in d["buckets"]:
            lines.append(f"| {b.key} | {b.total} | {b.errors} | {b.error_rate * 100:.1f}% |")
    else:
        lines.append("No timestamped entries; trend unavailable.")
    lines += ["", "## Spike Periods", ""]
    if d["spikes"]:
        lines += ["| Bucket | Errors | Baseline | Multiplier |", "|---|---|---|---|"]
        for s in d["spikes"]:
            lines.append(f"| {s.bucket} | {s.count} | {s.baseline} | {s.multiplier}x |")
    else:
        lines.append("No spikes detected.")
    lines.append("")
    return "\n".join(lines)


def generate_text_report(entries: list[LogEntry], bad_lines: int = 0, top_n: int = 10,
                         granularity: str = "hour", window: int = 3,
                         threshold_multiplier: float = 3.0, min_count: int = 5) -> str:
    d = _collect(entries, bad_lines, top_n, granularity, window, threshold_multiplier, min_count)
    rate = (d["error_total"] / d["total"] * 100) if d["total"] else 0.0
    lines = [
        "Log Analysis Report",
        "===================",
        f"Total entries: {d['total']}",
        f"Bad lines skipped: {d['bad_lines']}",
        f"Error entries: {d['error_total']} ({rate:.1f}%)",
        "",
        "Level distribution:",
    ]
    for lvl, count in d["levels"].items():
        lines.append(f"  {lvl}: {count}")
    lines += ["", "Top error patterns:"]
    if d["top_errors"]:
        for i, c in enumerate(d["top_errors"], 1):
            lines.append(f"  {i}. [{c.count}] {c.template}")
    else:
        lines.append("  (none)")
    lines += ["", f"Trend by {granularity}:"]
    if d["buckets"]:
        for b in d["buckets"]:
            lines.append(f"  {b.key}  total={b.total} errors={b.errors} rate={b.error_rate * 100:.1f}%")
    else:
        lines.append("  (no timestamped entries)")
    lines += ["", "Spike periods:"]
    if d["spikes"]:
        for s in d["spikes"]:
            lines.append(f"  {s.bucket}  errors={s.count} baseline={s.baseline} multiplier={s.multiplier}x")
    else:
        lines.append("  (none)")
    return "\n".join(lines) + "\n"
