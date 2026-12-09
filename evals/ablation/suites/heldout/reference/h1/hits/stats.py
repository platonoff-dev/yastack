"""Small statistics helpers."""

import math


def percentile(values, q):
    """Nearest-rank percentile of ``values``, for 0 < q < 100."""
    ordered = sorted(values)
    rank = math.ceil(len(ordered) * q / 100)
    return ordered[max(rank, 1) - 1]


def mean(values):
    return round(sum(values) / len(values))
