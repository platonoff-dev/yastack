"""The ``top`` and ``paths`` commands."""

from collections import Counter, defaultdict

from hits.filters import strip_query
from hits.stats import mean

KEYS = {
    "path": lambda req: strip_query(req.path),
    "ip": lambda req: req.ip,
    "agent": lambda req: req.agent,
}


def top_lines(reqs, by="path", n=10):
    counts = Counter(KEYS[by](req) for req in reqs)
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [f"{count:>6}  {key}" for key, count in ranked[:n]]


def path_lines(reqs, n=10):
    durations = defaultdict(list)
    for req in reqs:
        durations[strip_query(req.path)].append(req.duration_ms)
    ranked = sorted(durations.items(), key=lambda item: (-len(item[1]), item[0]))[:n]
    width = max(len("path"), *(len(path) for path, _ in ranked))
    lines = [f"{'path':<{width}}  {'requests':>8}  {'avg':>7}  {'p95':>7}"]
    for path, times in ranked:
        times = sorted(times)
        p95 = times[int(len(times) * 0.95)]
        lines.append(f"{path:<{width}}  {len(times):>8}  {mean(times):>5}ms  {p95:>5}ms")
    return lines
