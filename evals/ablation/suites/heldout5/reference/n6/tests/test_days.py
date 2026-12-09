import datetime as dt
import io
import unittest

from gauge.days import group_days
from gauge.readings import parse_readings

HEADER = "time,station,temp_c,rain_mm,wind_kmh,gust_kmh\n"


class GroupDaysTest(unittest.TestCase):
    def setUp(self):
        self.readings = parse_readings(
            io.StringIO(
                HEADER
                + "2026-01-18 23:00,kew,1.5,0,5,0\n"
                + "2026-01-18 24:00,kew,1.0,0,5,0\n"
                + "2026-01-18 23:00,hill,0.5,0,5,0\n"
                + "2026-01-19 00:00,kew,0.5,0,5,0\n"
            )
        )

    def stamps(self, groups):
        return {key: [r.stamp for r in rows] for key, rows in groups.items()}

    def test_groups_by_station_and_day(self):
        d18, d19 = dt.date(2026, 1, 18), dt.date(2026, 1, 19)
        self.assertEqual(
            self.stamps(group_days(self.readings)),
            {
                ("kew", d18): ["2026-01-18 23:00", "2026-01-18 24:00"],
                ("hill", d18): ["2026-01-18 23:00"],
                ("kew", d19): ["2026-01-19 00:00"],
            },
        )

    def test_filters(self):
        d19 = dt.date(2026, 1, 19)
        self.assertEqual(
            list(group_days(self.readings, station="hill")), [("hill", d19 - dt.timedelta(1))]
        )
        self.assertEqual(list(group_days(self.readings, start=d19)), [("kew", d19)])
        self.assertEqual(len(group_days(self.readings, end=d19 - dt.timedelta(1))), 2)


if __name__ == "__main__":
    unittest.main()
