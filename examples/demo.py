"""Deterministic demo: generate a sample log, analyze it, print the report.

Run from the repository root:
    PYTHONPATH=src python3 examples/demo.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from log_analyzer import cluster_errors, detect_spikes, generate_text_report, parse_lines


def build_sample_log() -> list[str]:
    lines: list[str] = []
    # Quiet morning hours: mostly INFO, an occasional error.
    for hour in (8, 9, 10):
        for i in range(10):
            lines.append(f"2026-12-09 {hour:02d}:{i * 5:02d}:00 INFO Request handled in {20 + i} ms for user {1000 + i}")
        lines.append(f"2026-12-09 {hour:02d}:30:00 ERROR Database connection timeout after 3000 ms to 10.0.0.5:5432")
    # 11:00 spike: the database goes down and errors flood in.
    for i in range(18):
        lines.append(f"2026-12-09 11:{i * 3:02d}:00 ERROR Database connection timeout after {3000 + i * 100} ms to 10.0.0.5:5432")
    for i in range(6):
        lines.append(f"2026-12-09 11:{i * 7:02d}:30 ERROR Failed to write /var/log/app/session-{i}.tmp: disk full")
    for i in range(5):
        lines.append(f"2026-12-09 11:{i * 9:02d}:15 WARN Retry {i + 1} for upstream api-gateway")
    # Recovery hour.
    for i in range(8):
        lines.append(f"2026-12-09 12:{i * 6:02d}:00 INFO Request handled in {25 + i} ms for user {2000 + i}")
    lines.append("2026-12-09 12:45:00 ERROR Database connection timeout after 3000 ms to 10.0.0.5:5432")
    # Two malformed JSON-looking lines to show bad-line counting in JSON mode is
    # separate; in text mode these parse as INFO, so instead add a broken line
    # that JSON mode would reject -- here we keep the demo in text mode and
    # simply include one empty line (skipped, not counted as bad).
    lines.append("")
    return lines


def main() -> None:
    lines = build_sample_log()
    entries, bad = parse_lines(lines, fmt="text")
    print("=== log-analyzer-pro demo ===")
    print(f"Parsed entries: {len(entries)} (bad lines: {bad})")
    print()
    print("Top error patterns:")
    for c in cluster_errors(entries, top_n=5):
        print(f"  [{c.count}] {c.template}")
    print()
    print("Detected spikes (hourly, errors):")
    spikes = detect_spikes(entries, granularity="hour")
    if spikes:
        for s in spikes:
            print(f"  {s.bucket}: {s.count} errors (baseline {s.baseline}, {s.multiplier}x)")
    else:
        print("  (none)")
    print()
    print(generate_text_report(entries, bad_lines=bad, top_n=5), end="")


if __name__ == "__main__":
    main()
