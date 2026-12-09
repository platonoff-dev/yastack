"""The extremes command: each station's records over the readings.

Records count every reading, including those on incomplete days. Ties go to the earliest.
"""

from . import fmt
from .stations import label


def records(rows):
    hottest = coldest = gust = None
    rain_by_day = {}
    for r in rows:
        if r.rain_mm is not None:
            rain_by_day[r.day] = rain_by_day.get(r.day, 0.0) + r.rain_mm
        # A gust of 0 means no gust was seen (README, "Readings").
        if r.gust_kmh and (gust is None or r.gust_kmh > gust.gust_kmh):
            gust = r
        if r.temp_c is None:
            continue
        if hottest is None or r.temp_c > hottest.temp_c:
            hottest = r
        if coldest is None or r.temp_c < coldest.temp_c:
            coldest = r
    wettest = None
    for day in sorted(rain_by_day):
        if wettest is None or rain_by_day[day] > rain_by_day[wettest]:
            wettest = day
    return [
        ("hottest", hottest and hottest.temp_c, hottest and hottest.stamp),
        ("coldest", coldest and coldest.temp_c, coldest and coldest.stamp),
        ("wettest", wettest and rain_by_day[wettest], wettest and wettest.isoformat()),
        ("gust", gust and gust.gust_kmh, gust and gust.stamp),
    ]


def extremes(readings, stations, station=None, start=None, end=None):
    by_station = {}
    for r in readings:
        if station is not None and r.station != station:
            continue
        if (start is not None and r.day < start) or (end is not None and r.day > end):
            continue
        by_station.setdefault(r.station, []).append(r)
    if not by_station:
        return ["No readings."]
    lines = []
    for sid in sorted(by_station):
        if lines:
            lines.append("")
        lines.append(label(stations, sid))
        for name, value, when in records(by_station[sid]):
            lines.append(f"  {name:<8}{fmt.num(value):>6}  {when or ''}".rstrip())
    return lines
