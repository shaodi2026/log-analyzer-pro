# log-analyzer-pro

A zero-dependency Python tool for analyzing log files: parse plain text, JSON lines, or CSV logs, cluster recurring error patterns, track error-rate trends by hour or day, detect error spikes against a sliding baseline, and generate a Markdown or text report.

Built for the everyday operations question: "the service misbehaved last night — what actually happened, when did it start, and which error dominated?"

## Use Cases

- **Incident triage**: point it at an application log after an outage and get the top error patterns and the exact hour the errors spiked, instead of scrolling thousands of lines.
- **Weekly operations review**: run it on a schedule over the week's logs and attach the Markdown report to a weekly ops summary.
- **Release regression check**: compare the error-rate trend before and after a deploy; a spike bucket right after release time is visible at a glance.
- **Log hygiene audits**: bad-line counts surface malformed or truncated log output, and clustering reveals noisy errors that flood the log without new information.
- **Capacity and reliability discussions**: hourly error rates give concrete numbers for post-incident reviews instead of anecdotes.

## Features

- **Multi-format parsing**: plain text (`2026-12-09 10:15:30 ERROR ...`, bracketed variants, level-only lines), JSON lines (`timestamp`/`ts`, `level`/`severity`, `message`/`msg` aliases, epoch timestamps), and CSV (with or without a header row). Malformed lines are counted and skipped, never crash the run.
- **Error-pattern clustering**: messages are normalized into templates — numbers become `<NUM>`, UUIDs `<ID>`, IPs `<IP>`, paths `<PATH>`, hex IDs `<HEX>`, quoted strings `<STR>` — then grouped and ranked by count with real examples kept.
- **Time-window trends**: entries are bucketed by minute, hour, or day with totals, error counts, and error rates per bucket.
- **Spike detection**: each bucket is compared against the mean of the previous N buckets; buckets at or above a configurable multiplier (default 3x) and minimum count are flagged as spikes.
- **Reports**: Markdown (tables, ready to paste into an issue or wiki) or plain text, covering totals, level distribution, top errors, trends, and spike periods.
- **Zero dependencies**: Python 3.11+ standard library only.

## Installation

```bash
git clone <this-repository>
cd log-analyzer-pro
pip install .
```

Or run without installing, from the repository root:

```bash
PYTHONPATH=src python3 -m log_analyzer.cli app.log
```

## Quick Start

```bash
# Analyze a log file and print a Markdown report
log-analyzer app.log

# JSON-lines log, daily trend, top 5 errors, written to a file
log-analyzer app.jsonl --format json --granularity day --top 5 --output report.md

# Tune spike detection: flag buckets at 2.5x baseline with at least 10 errors
log-analyzer app.log --spike-multiplier 2.5 --spike-min-count 10
```

As a library:

```python
from log_analyzer import parse_file, cluster_errors, detect_spikes, generate_report

entries, bad_lines = parse_file("app.log")
print(cluster_errors(entries, top_n=5))
print(detect_spikes(entries, granularity="hour"))
print(generate_report(entries, bad_lines=bad_lines))
```

## Example

`examples/demo.py` generates a deterministic sample log (a quiet morning, a database-outage spike at 11:00, then recovery) and analyzes it. Run it with:

```bash
PYTHONPATH=src python3 examples/demo.py
```

Its actual output:

```text
=== log-analyzer-pro demo ===
Parsed entries: 71 (bad lines: 0)

Top error patterns:
  [22] Database connection timeout after <NUM> ms to <IP>
  [6] Failed to write <PATH>: disk full

Detected spikes (hourly, errors):
  2026-12-09 11:00: 24 errors (baseline 1.0, 24.0x)

Log Analysis Report
===================
Total entries: 71
Bad lines skipped: 0
Error entries: 28 (39.4%)

Level distribution:
  INFO: 38
  ERROR: 28
  WARN: 5

Top error patterns:
  1. [22] Database connection timeout after <NUM> ms to <IP>
  2. [6] Failed to write <PATH>: disk full

Trend by hour:
  2026-12-09 08:00  total=11 errors=1 rate=9.1%
  2026-12-09 09:00  total=11 errors=1 rate=9.1%
  2026-12-09 10:00  total=11 errors=1 rate=9.1%
  2026-12-09 11:00  total=29 errors=24 rate=82.8%
  2026-12-09 12:00  total=9 errors=1 rate=11.1%

Spike periods:
  2026-12-09 11:00  errors=24 baseline=1.0 multiplier=24.0x
```

## How It Works

1. **Parse**: each line becomes a `LogEntry` (timestamp, level, message). Unparseable JSON or empty-message CSV rows increment the bad-line counter.
2. **Cluster**: error messages are normalized into templates and counted, so "timeout after 3000 ms" and "timeout after 4500 ms" are one pattern, not two.
3. **Trend**: timestamped entries are bucketed by minute, hour, or day; each bucket carries total count, error count, and error rate.
4. **Detect spikes**: a bucket is a spike when its error count reaches the configured multiplier over the mean of the previous buckets (default window 3, multiplier 3.0, minimum 5 errors).
5. **Report**: everything is rendered as Markdown or text.

## Limitations

- Parsing covers common text, JSON-lines, and CSV shapes. Highly custom formats (multi-line stack traces as single entries, syslog RFC 5424 structured data, binary logs) are not parsed into structured fields; stack-trace lines fall back to INFO entries rather than being attached to their parent error.
- Entries without a parseable timestamp still count toward totals, levels, and clustering, but are excluded from trends and spike detection.
- Spike detection is a transparent baseline-multiplier heuristic, not a statistical anomaly model. Very seasonal traffic (e.g., weekday vs weekend) can need a wider baseline window or a higher multiplier.
- Clustering is template-based: two messages that differ in wording (not just in numbers, IDs, or paths) form separate patterns.
- The whole file is read into memory. For multi-gigabyte logs, split the file by day or service first, or analyze a recent window.

## Monetization and Service Integration

This tool is free and open source; the revenue path is services built on top of it for teams that have logs but no time to read them:

- **Log inspection weekly reports**: a recurring service that runs the analyzer over a client's application logs each week and delivers a short report — top error patterns, error-rate trend, and spike periods with a plain-language summary of what changed. The Markdown output drops straight into email, chat, or a wiki.
- **Spike alerting integration**: wire the spike detector into a cron job or CI pipeline so a bucket crossing the multiplier threshold triggers a notification (chat webhook, email) with the top clustered error attached, giving small teams alerting without a full observability platform.
- **Incident and postmortem reports**: after an outage, generate the timeline (when errors started, how high the rate went, which pattern dominated) as the factual backbone of a postmortem document.
- **Log-format onboarding**: adapt the parser to a client's in-house log format and deliver a tailored analyzer configuration as a one-off engagement.
- **Managed log hygiene**: periodic audits that flag noisy error patterns and malformed output, with recommendations to fix logging at the source.

Each of these is a concrete, sellable deliverable: a report, an alert hookup, or a postmortem pack — priced per engagement or as a monthly retainer, with this repository as the free, inspectable engine underneath.

## Roadmap

- Multi-line entry support so stack traces attach to their parent error line.
- Streaming mode for very large files without loading everything into memory.
- Additional parsers: syslog, Apache/Nginx combined access logs, and logfmt.
- Comparison mode: diff two reports (before/after a deploy) and highlight changed patterns.
- Optional HTML report output with inline trend charts.
- Configurable normalization rules via a small JSON config file.

## FAQ

### My log file is huge — will this be slow?

Parsing and clustering are linear scans with regex normalization, so a few hundred thousand lines process in seconds on a typical machine. The current version loads the file into memory, so for multi-gigabyte logs, analyze a recent slice (for example, today's rotated file) rather than the full archive. Streaming support is on the roadmap.

### My logs don't look like your examples. Will it still work?

Probably. Text parsing accepts common shapes — `2026-12-09 10:15:30 ERROR message`, bracketed timestamps and levels, `ERROR: message`, and even bare lines (counted as INFO). JSON lines accept `timestamp`/`ts`/`time`, `level`/`severity`, and `message`/`msg` aliases. CSV works with or without a header. If your format is truly custom, the bad-line count in the report tells you how much was skipped, and the parser module is small enough to adapt.

### Why did two similar errors show up as separate patterns?

Clustering groups messages that differ only in variable parts — numbers, UUIDs, IPs, paths, hex IDs, and quoted strings. If the wording itself differs ("connection refused" vs "connection reset by peer"), they are treated as different patterns on purpose, because they usually have different causes. Check the example line kept with each pattern to see the exact wording.

### What counts as a "spike", and can I tune it?

A bucket (hour by default) is flagged when its error count is at least 3 times the average of the previous 3 buckets and at least 5 errors in absolute terms. All three knobs are adjustable: `--spike-multiplier`, `--spike-window`, and `--spike-min-count`. For noisy services, raise the multiplier; for quiet ones, lower the minimum count.

### Does it send my logs anywhere?

No. Everything runs locally with the Python standard library only — no network calls, no telemetry. Your logs never leave the machine you run it on.

## Development

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 examples/demo.py
```

The test suite includes randomized oracle tests: seeded random log sets are checked against independent brute-force reference implementations for clustering counts, trend buckets, and spike detection.

## License

MIT. See [LICENSE](LICENSE).
