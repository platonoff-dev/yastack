"""Small statistics helpers."""


def percentile(values, q):
    """Nearest-rank percentile of ``values``, for 0 < q < 100."""
    ordered = sorted(values)
    return ordered[int(len(ordered) * q / 100)]


def mean(values):
    return round(sum(values) / len(values))
