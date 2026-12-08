"""The ``hourly`` command."""

from collections import Counter


def hourly_lines(reqs):
    counts = Counter(req.time.hour for req in reqs)
    return [f"{hour:02d}:00  {counts[hour]}" for hour in sorted(counts)]
