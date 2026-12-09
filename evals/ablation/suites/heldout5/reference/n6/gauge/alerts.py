"""The alerts command: frost, gale and heavy rain days.

Alerts consider every day with readings, complete or not.
"""

from .days import group_days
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
    days = group_days(readings, station, start, end)
    lines = []
    for sid, day in sorted(days, key=lambda key: (key[1], key[0])):
        for alert in day_alerts(summarise_day(days[sid, day]), stations[sid]):
            lines.append(f"{day}  {sid}  {alert}")
    return lines or ["No alerts."]
