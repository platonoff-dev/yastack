import io
import unittest

from gauge.daily import daily
from gauge.extremes import extremes
from gauge.monthly import monthly
from gauge.readings import parse_readings
from gauge.stations import Station
from gauge.summary import summarise_day

HEADER = "time,station,temp_c,rain_mm,wind_kmh,gust_kmh\n"
STATIONS = {
    "kew": Station("kew", "Kew Gardens", 0.8),
    "hill": Station("hill", "Hill Farm", 1.5),
}


def day(date, station, temps, rain=0.1, wind=10, gust=0):
    """CSV rows for one station and day, one reading per hour."""
    return "".join(
        f"{date} {h:02d}:00,{station},{t},{rain},{wind},{gust}\n" for h, t in enumerate(temps)
    )


def parse(text):
    return parse_readings(io.StringIO(HEADER + text))


WARM = [5.5] * 12 + [8.5] * 12
COOL = [1.5] * 12 + [4.5] * 12


class SummaryTest(unittest.TestCase):
    def test_summary(self):
        s = summarise_day(parse(day("2026-01-18", "kew", WARM, gust=30)))
        self.assertEqual((s.low, s.high, s.mean), (5.5, 8.5, 7.0))
        self.assertAlmostEqual(s.rain, 2.4)
        self.assertEqual((s.wind, s.gust, s.complete), (10, 30, True))

    def test_incomplete_day(self):
        self.assertFalse(summarise_day(parse(day("2026-01-18", "kew", WARM[:17]))).complete)
        self.assertTrue(summarise_day(parse(day("2026-01-18", "kew", WARM[:18]))).complete)

    def test_zero_degrees_is_a_reading(self):
        s = summarise_day(parse(day("2026-01-18", "kew", [0.0, 0.5] * 12)))
        self.assertEqual((s.low, s.high, s.mean, s.complete), (0.0, 0.5, 0.25, True))

    def test_zero_gust_is_no_gust(self):
        self.assertIsNone(summarise_day(parse(day("2026-01-18", "kew", WARM, gust=0))).gust)


class DailyTest(unittest.TestCase):
    def test_daily(self):
        readings = parse(day("2026-01-18", "kew", WARM) + day("2026-01-19", "kew", COOL[:10]))
        self.assertEqual(
            daily(readings, STATIONS),
            [
                "station  date         low  high  mean  rain  wind  gust",
                "kew      2026-01-18   5.5   8.5   7.0   2.4  10.0     -",
                "kew      2026-01-19*  1.5   1.5   1.5   1.0  10.0     -",
            ],
        )

    def test_filters(self):
        readings = parse(
            day("2026-01-18", "kew", WARM)
            + day("2026-01-19", "kew", COOL)
            + day("2026-01-19", "hill", COOL)
        )
        lines = daily(readings, STATIONS, station="kew", start=readings[30].day)
        self.assertEqual([line.split()[:2] for line in lines[1:]], [["kew", "2026-01-19"]])

    def test_no_readings(self):
        self.assertEqual(daily([], STATIONS), ["No readings."])


class MonthlyTest(unittest.TestCase):
    def test_monthly_counts_complete_days(self):
        readings = parse(
            day("2026-01-30", "kew", WARM, rain=0.5)
            + day("2026-01-31", "kew", COOL, rain=0.5)
            + day("2026-02-01", "kew", [-3.5] * 10)
        )
        self.assertEqual(
            monthly(readings, STATIONS),
            [
                "Kew Gardens (kew)",
                "month    days  mean  low  high  rain",
                "2026-01     2   5.0  1.5   8.5  24.0",
                "2026-02     0     -    -     -     -",
            ],
        )

    def test_mean_counts_zero_degrees(self):
        readings = parse(day("2026-01-18", "kew", [0.0] * 12 + [3.0] * 12))
        self.assertEqual(monthly(readings, STATIONS)[2], "2026-01     1   1.5  0.0   3.0   2.4")


class ExtremesTest(unittest.TestCase):
    def test_records(self):
        readings = parse(
            day("2026-01-18", "hill", COOL, gust=40)
            + day("2026-01-19", "hill", WARM[:6], rain=3, gust=0)
            + day("2026-01-20", "hill", [-2.5, 9.5], rain=9, gust=41)
        )
        self.assertEqual(
            extremes(readings, STATIONS),
            [
                "Hill Farm (hill)",
                "  hottest    9.5  2026-01-20 01:00",
                "  coldest   -2.5  2026-01-20 00:00",
                "  wettest   18.0  2026-01-19",
                "  gust      41.0  2026-01-20 00:00",
            ],
        )

    def test_ties_go_to_the_earliest(self):
        readings = parse(day("2026-01-18", "kew", COOL) + day("2026-01-19", "kew", COOL))
        lines = extremes(readings, STATIONS)
        self.assertIn("  hottest    4.5  2026-01-18 12:00", lines)
        self.assertIn("  coldest    1.5  2026-01-18 00:00", lines)
        self.assertIn("  gust         -", lines)

    def test_zero_degrees_can_be_coldest(self):
        readings = parse(day("2026-01-18", "kew", [2.5, 0.0, 1.5]))
        self.assertIn("  coldest    0.0  2026-01-18 01:00", extremes(readings, STATIONS))


if __name__ == "__main__":
    unittest.main()
