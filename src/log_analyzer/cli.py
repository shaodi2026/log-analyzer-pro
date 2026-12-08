"""Command-line interface: log-analyzer <file> [options]."""
from __future__ import annotations

import argparse
import sys

from .parsers import parse_file
from .report import generate_report, generate_text_report


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="log-analyzer", description="Analyze log files: cluster errors, trend by time window, detect spikes.")
    p.add_argument("file", help="Path to the log file")
    p.add_argument("--format", choices=["auto", "text", "json", "csv"], default="auto", help="Log format (default: auto)")
    p.add_argument("--top", type=int, default=10, help="Number of top error patterns (default: 10)")
    p.add_argument("--granularity", choices=["hour", "day", "minute"], default="hour", help="Trend bucket size (default: hour)")
    p.add_argument("--spike-multiplier", type=float, default=3.0, help="Spike threshold multiplier over baseline (default: 3.0)")
    p.add_argument("--spike-window", type=int, default=3, help="Baseline window in buckets (default: 3)")
    p.add_argument("--spike-min-count", type=int, default=5, help="Minimum absolute count for a spike (default: 5)")
    p.add_argument("--output-format", choices=["markdown", "text"], default="markdown", help="Report format (default: markdown)")
    p.add_argument("--output", default=None, help="Write report to this file instead of stdout")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        entries, bad = parse_file(args.file, fmt=args.format)
    except OSError as exc:
        print(f"error: cannot read {args.file}: {exc}", file=sys.stderr)
        return 2
    kwargs = dict(bad_lines=bad, top_n=args.top, granularity=args.granularity,
                  window=args.spike_window, threshold_multiplier=args.spike_multiplier,
                  min_count=args.spike_min_count)
    report = generate_report(entries, **kwargs) if args.output_format == "markdown" else generate_text_report(entries, **kwargs)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(report)
        print(f"Report written to {args.output} ({len(entries)} entries, {bad} bad lines)")
    else:
        sys.stdout.write(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
