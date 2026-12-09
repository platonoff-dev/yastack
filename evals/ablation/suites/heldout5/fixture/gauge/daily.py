"""The daily command: one line per station and day."""

from . import fmt
from .summary import summarise_day

HEADER = ["station", "date", "low", "high", "mean", "rain", "wind", "gust"]


def daily(readings, stations, station=None, start=None, end=None):
    by_station = {}
    for r in readings:
        if station is not None and r.station != station:
            continue
        if (start is not None and r.day < start) or (end is not None and r.day > end):
            continue
        by_station.setdefault(r.station, {}).setdefault(r.day, []).append(r)
    if not by_station:
        return ["No readings."]
    rows = []
    # Stations in the order they first appear in the file, days in date order.
    for sid, days in by_station.items():
        for day in sorted(days):
            s = summarise_day(days[day])
            date = day.isoformat() + ("" if s.complete else "*")
            values = (s.low, s.high, s.mean, s.rain, s.wind, s.gust)
            rows.append([sid, date, *map(fmt.num, values)])
    return fmt.table(HEADER, rows, left=2)
