"""The ``summary`` and ``errors`` commands."""

from collections import Counter

from hits.filters import is_server_error, strip_query
from hits.stats import percentile


def summary_lines(reqs):
    durations = [req.duration_ms for req in reqs]
    errors = sum(1 for req in reqs if is_server_error(req))
    total_bytes = sum(req.size for req in reqs)
    return [
        f"requests  {len(reqs)}",
        f"errors    {errors} ({errors / len(reqs):.1%})",
        f"bytes     {total_bytes}",
        f"p50       {percentile(durations, 50)}ms",
        f"p95       {percentile(durations, 95)}ms",
        f"p99       {percentile(durations, 99)}ms",
    ]


def error_lines(reqs):
    counts = Counter((req.status, strip_query(req.path)) for req in reqs if is_server_error(req))
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0][1], item[0][0]))
    lines = [f"server errors: {sum(counts.values())}"]
    lines += [f"{count:>6}  {status} {path}" for (status, path), count in ranked]
    return lines
