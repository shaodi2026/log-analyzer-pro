# Changelog

All notable changes to this project are documented in this file.
The format follows Keep a Changelog, and this project uses semantic versioning.

## [1.0.0] - 2026-12-09

### Added
- Multi-format log parsing: plain text, JSON lines, and CSV, with bad-line counting instead of crashes.
- Error-pattern clustering: messages are normalized (numbers, UUIDs, IPs, hex IDs, paths, quoted strings become placeholders) and grouped with Top N counts.
- Time-window trend statistics: hourly/daily/minute buckets with totals, error counts, and error rates.
- Spike detection: sliding-window baseline versus current window with a multiplier threshold and minimum count.
- Markdown and plain-text analysis reports covering totals, level distribution, top errors, trends, and spike periods.
- Command-line interface (`log-analyzer`) and a deterministic runnable demo.
