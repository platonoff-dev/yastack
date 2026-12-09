"""The alerts command: frost, gale and heavy rain days.

Alerts consider every day with readings, complete or not.
"""

from .summary import summarise_day

GALE_KMH = 75.0
HEAVY_RAIN_MM = 25.0


def day_alerts(summary, station):
    found = []
    # Frost forms at grass level, which runs colder than the air the logger measures.
    if summary.low is not None and summary.low - station.grass_offset <= 0:
        found.append("frost")
    if summary.gust is not None and summary.gust >= GALE_KMH:
        found.append(f"gale (gust {summary.gust:.1f})")
    if summary.rain is not None and summary.rain >= HEAVY_RAIN_MM:
        found.append(f"heavy rain ({summary.rain:.1f} mm)")
    return found


def alerts(readings, stations, station=None, start=None, end=None):
    days = {}
    for r in readings:
        if station is not None and r.station != station:
            continue
        if (start is not None and r.day < start) or (end is not None and r.day > end):
            continue
        days.setdefault((r.day, r.station), []).append(r)
    lines = []
    for day, sid in sorted(days):
        for alert in day_alerts(summarise_day(days[day, sid]), stations[sid]):
            lines.append(f"{day}  {sid}  {alert}")
    return lines or ["No alerts."]
