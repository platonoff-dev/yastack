import datetime as dt
import io
import time
import unittest

from gauge.readings import ReadingError, parse_readings

HEADER = "time,station,temp_c,rain_mm,wind_kmh,gust_kmh\n"


def parse(text):
    return parse_readings(io.StringIO(text))


class ParseTest(unittest.TestCase):
    def test_reads_columns(self):
        (r,) = parse(HEADER + "2026-01-18 06:00,kew,-1.5,0.2,12,30\n")
        self.assertEqual(r.station, "kew")
        self.assertEqual(r.time, dt.datetime(2026, 1, 18, 6))
        self.assertEqual(r.day, dt.date(2026, 1, 18))
        self.assertEqual((r.temp_c, r.rain_mm, r.wind_kmh, r.gust_kmh), (-1.5, 0.2, 12, 30))
        self.assertEqual(r.line, 2)

    def test_blank_cells_are_none(self):
        (r,) = parse(HEADER + "2026-01-18 06:00,kew,,,,\n")
        self.assertEqual((r.temp_c, r.rain_mm, r.wind_kmh, r.gust_kmh), (None, None, None, None))

    def test_columns_in_any_order(self):
        text = (
            "station,gust_kmh,time,wind_kmh,rain_mm,temp_c,note\nkew,0,2026-01-18 06:00,3,0,4.5,x\n"
        )
        (r,) = parse(text)
        self.assertEqual((r.station, r.temp_c, r.wind_kmh), ("kew", 4.5, 3))

    def test_2400_belongs_to_the_day_written(self):
        (r,) = parse(HEADER + "2026-01-18 24:00,kew,2.0,0,5,0\n")
        self.assertEqual(r.day, dt.date(2026, 1, 18))
        self.assertEqual(r.time, dt.datetime(2026, 1, 19, 0, 0))

    def test_first_of_duplicate_readings_wins(self):
        readings = parse(
            HEADER
            + "2026-01-18 06:00,kew,2.0,0,5,0\n"
            + "2026-01-18 06:00,hill,1.0,0,5,0\n"
            + "2026-01-18 06:00,kew,9.0,0,5,0\n"
        )
        self.assertEqual([(r.station, r.temp_c) for r in readings], [("kew", 2.0), ("hill", 1.0)])

    def test_2400_and_next_midnight_are_two_readings(self):
        readings = parse(
            HEADER + "2026-01-18 24:00,kew,2.0,0,5,0\n2026-01-19 00:00,kew,1.0,0,5,0\n"
        )
        self.assertEqual([r.temp_c for r in readings], [2.0, 1.0])

    def test_large_file_is_fast(self):
        rows = [
            f"2026-{m:02d}-{d:02d} {h:02d}:00,s{s},1.5,0,5,0\n"
            for s in range(6)
            for m in range(1, 13)
            for d in range(1, 29)
            for h in range(24)
        ]
        start = time.perf_counter()
        self.assertEqual(len(parse(HEADER + "".join(rows + rows[:1000]))), len(rows))
        self.assertLess(time.perf_counter() - start, 5)


class ErrorTest(unittest.TestCase):
    def check(self, text, message):
        with self.assertRaises(ReadingError) as e:
            parse(text)
        self.assertIn(message, str(e.exception))

    def test_missing_column(self):
        self.check("time,station,temp_c,rain_mm,wind_kmh\n", "missing column: gust_kmh")

    def test_bad_time(self):
        self.check(HEADER + "2026-01-18T06:00,kew,2,0,5,0\n", "line 2: time")

    def test_empty_station(self):
        self.check(HEADER + "2026-01-18 06:00,,2,0,5,0\n", "line 2: station is empty")

    def test_not_a_number(self):
        self.check(HEADER + "2026-01-18 06:00,kew,warm,0,5,0\n", "line 2: temp_c is not a number")

    def test_negative_rain(self):
        self.check(
            HEADER + "2026-01-18 06:00,kew,2,0,5,0\n2026-01-18 07:00,kew,2,-1,5,0\n",
            "line 3: rain_mm must not be negative",
        )


if __name__ == "__main__":
    unittest.main()
