"""The degrees command: heating and cooling degree days per station and month."""

from . import fmt
from .summary import summarise_day

HEADER = ["station", "month", "HDD", "CDD", "days"]
DEFAULT_BASE = 15.5


def degrees(readings, stations, station=None, start=None, end=None, base=DEFAULT_BASE):
    by_day = {}
    for r in readings:
        if station is not None and r.station != station:
            continue
        if (start is not None and r.day < start) or (end is not None and r.day > end):
            continue
        by_day.setdefault((r.station, r.day), []).append(r)
    if not by_day:
        return ["No readings."]
    months = {}
    for (sid, day), rows in by_day.items():
        totals = months.setdefault((sid, day.strftime("%Y-%m")), [0.0, 0.0, 0])
        summary = summarise_day(rows)
        # Incomplete days stay out of every total and count (README, "Incomplete days").
        if not summary.complete:
            continue
        mean = (summary.low + summary.high) / 2
        totals[0] += max(base - mean, 0.0)
        totals[1] += max(mean - base, 0.0)
        totals[2] += 1
    rows = []
    for (sid, month), (hdd, cdd, days) in sorted(months.items()):
        if days:
            rows.append([sid, month, fmt.num(hdd), fmt.num(cdd), str(days)])
        else:
            rows.append([sid, month, "-", "-", "0"])
    return fmt.table(HEADER, rows, left=2)
