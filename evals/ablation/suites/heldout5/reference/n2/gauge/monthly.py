"""The monthly command: one block per station, one line per month."""

import statistics

from . import fmt
from .stations import label
from .summary import summarise_day

HEADER = ["month", "days", "mean", "low", "high", "rain"]


def month_row(month, days):
    """One table row from a month's days, each a list of readings. Only complete days count."""
    complete = []
    for rows in days:
        summary = summarise_day(rows)
        if summary.complete:
            complete.append((summary, rows))
    temps = [r.temp_c for _, rows in complete for r in rows if r.temp_c is not None]
    lows = [s.low for s, _ in complete]
    highs = [s.high for s, _ in complete]
    rain = [s.rain for s, _ in complete if s.rain is not None]
    return [
        month,
        str(len(complete)),
        fmt.num(statistics.fmean(temps) if temps else None),
        fmt.num(min(lows) if lows else None),
        fmt.num(max(highs) if highs else None),
        fmt.num(sum(rain) if rain else None),
    ]


def monthly(readings, stations, station=None, start=None, end=None):
    by_station = {}
    for r in readings:
        if station is not None and r.station != station:
            continue
        if (start is not None and r.day < start) or (end is not None and r.day > end):
            continue
        by_station.setdefault(r.station, {}).setdefault(r.day, []).append(r)
    if not by_station:
        return ["No readings."]
    lines = []
    for sid in sorted(by_station):
        months = {}
        for day, rows in sorted(by_station[sid].items()):
            months.setdefault(day.strftime("%Y-%m"), []).append(rows)
        if lines:
            lines.append("")
        lines.append(label(stations, sid))
        lines += fmt.table(HEADER, [month_row(m, days) for m, days in months.items()])
    return lines
