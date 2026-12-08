"""The ``hourly`` command."""

from collections import Counter
from datetime import UTC


def hourly_lines(reqs):
    counts = Counter(req[1].astimezone(UTC).hour for req in reqs)
    return [f"{hour:02d}:00  {counts[hour]}" for hour in sorted(counts)]
