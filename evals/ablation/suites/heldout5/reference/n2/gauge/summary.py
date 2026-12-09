"""Summary of one station's readings on one day."""

import statistics
from dataclasses import dataclass

# A day needs this many temperature readings to count. See "Incomplete days" in the README.
MIN_READINGS = 18


@dataclass(frozen=True)
class DaySummary:
    low: float | None
    high: float | None
    mean: float | None
    rain: float | None
    wind: float | None
    gust: float | None
    complete: bool


def reported_gusts(rows):
    """The gusts the logger reported.

    A gust of 0 means the logger saw no gust above the mean wind, not a gust of 0 km/h, so it is
    skipped like a blank cell (README, "Readings").
    """
    return [r.gust_kmh for r in rows if r.gust_kmh]


def summarise_day(rows):
    temps = [r.temp_c for r in rows if r.temp_c is not None]
    rain = [r.rain_mm for r in rows if r.rain_mm is not None]
    wind = [r.wind_kmh for r in rows if r.wind_kmh is not None]
    gusts = reported_gusts(rows)
    return DaySummary(
        low=min(temps) if temps else None,
        high=max(temps) if temps else None,
        mean=statistics.fmean(temps) if temps else None,
        rain=sum(rain) if rain else None,
        wind=statistics.fmean(wind) if wind else None,
        gust=max(gusts) if gusts else None,
        complete=len(temps) >= MIN_READINGS,
    )
