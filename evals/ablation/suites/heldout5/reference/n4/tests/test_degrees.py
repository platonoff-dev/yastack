import io
import unittest

from gauge.degrees import degrees
from gauge.readings import parse_readings

HEADER = "time,station,temp_c,rain_mm,wind_kmh,gust_kmh\n"


def day(date, station, temps):
    return "".join(f"{date} {h:02d}:00,{station},{t},0,10,0\n" for h, t in enumerate(temps))


def run(text, **kw):
    return degrees(parse_readings(io.StringIO(HEADER + text)), {}, **kw)


class DegreesTest(unittest.TestCase):
    def test_mean_is_average_of_low_and_high(self):
        # Readings average 6.5, but low and high average 9.5: 6.0 HDD, not 9.0.
        text = day("2026-01-18", "kew", [5.5] * 23 + [13.5])
        self.assertEqual(
            run(text),
            ["station  month    HDD  CDD  days", "kew      2026-01  6.0  0.0     1"],
        )

    def test_heating_and_cooling_in_one_month(self):
        text = day("2026-06-01", "kew", [10.5] * 24) + day("2026-06-02", "kew", [20.5] * 24)
        self.assertEqual(run(text)[1].split(), ["kew", "2026-06", "5.0", "5.0", "2"])
        self.assertEqual(run(text, base=18.3)[1].split(), ["kew", "2026-06", "7.8", "2.2", "2"])

    def test_incomplete_days_are_left_out(self):
        text = (
            day("2026-01-31", "kew", [5.5] * 24)
            + day("2026-02-01", "kew", [5.5] * 17)
            + day("2026-01-31", "hill", [3.5] * 17)
        )
        self.assertEqual(
            [line.split() for line in run(text)[1:]],
            [
                ["hill", "2026-01", "-", "-", "0"],
                ["kew", "2026-01", "10.0", "0.0", "1"],
                ["kew", "2026-02", "-", "-", "0"],
            ],
        )

    def test_no_readings(self):
        self.assertEqual(run(""), ["No readings."])


if __name__ == "__main__":
    unittest.main()
