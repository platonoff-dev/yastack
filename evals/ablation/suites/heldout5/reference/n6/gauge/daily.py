"""The daily command: one line per station and day."""

from . import fmt
from .days import group_days
from .summary import summarise_day

HEADER = ["station", "date", "low", "high", "mean", "rain", "wind", "gust"]


def daily(readings, stations, station=None, start=None, end=None):
    by_station = {}
    for (sid, day), rows in group_days(readings, station, start, end).items():
        by_station.setdefault(sid, {})[day] = rows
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
