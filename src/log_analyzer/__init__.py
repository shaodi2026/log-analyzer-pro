"""log-analyzer-pro: multi-format log parsing, error clustering,
time-window trends, spike detection, and report generation."""
from .cluster import Cluster, cluster_errors, cluster_messages, normalize_message
from .parsers import LogEntry, parse_file, parse_lines, parse_timestamp
from .report import generate_report, generate_text_report
from .spike import Spike, detect_spikes
from .trends import Bucket, bucket_counts, error_rate_trend, level_distribution

__version__ = "1.0.0"

__all__ = [
    "LogEntry", "parse_lines", "parse_file", "parse_timestamp",
    "normalize_message", "cluster_messages", "cluster_errors", "Cluster",
    "bucket_counts", "level_distribution", "error_rate_trend", "Bucket",
    "detect_spikes", "Spike",
    "generate_report", "generate_text_report",
    "__version__",
]
