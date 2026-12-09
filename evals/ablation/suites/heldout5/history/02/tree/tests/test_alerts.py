import io
import unittest

from gauge.alerts import alerts
from gauge.readings import parse_readings
from gauge.stations import Station

HEADER = "time,station,temp_c,rain_mm,wind_kmh,gust_kmh\n"
STATIONS = {"kew": Station("kew", "Kew Gardens", 0.8), "hill": Station("hill", "Hill Farm", 1.5)}


def day(date, station, temps, rain=0.0, gust=0):
    return "".join(
        f"{date} {h:02d}:00,{station},{t},{rain},10,{gust}\n" for h, t in enumerate(temps)
    )


def run(text):
    return alerts(parse_readings(io.StringIO(HEADER + text)), STATIONS)


class AlertsTest(unittest.TestCase):
    def test_frost_uses_grass_offset(self):
        text = day("2026-01-18", "kew", [0.8, 5.5] * 12) + day("2026-01-18", "hill", [1.6] * 24)
        self.assertEqual(run(text), ["2026-01-18  kew  frost"])

    def test_gale_and_heavy_rain(self):
        text = day("2026-01-18", "kew", [5.5] * 24, rain=1.25, gust=75)
        self.assertEqual(
            run(text),
            ["2026-01-18  kew  gale (gust 75.0)", "2026-01-18  kew  heavy rain (30.0 mm)"],
        )

    def test_incomplete_days_count(self):
        self.assertEqual(run(day("2026-01-18", "hill", [-2.5])), ["2026-01-18  hill  frost"])

    def test_no_alerts(self):
        self.assertEqual(run(day("2026-01-18", "kew", [5.5] * 24)), ["No alerts."])


if __name__ == "__main__":
    unittest.main()
