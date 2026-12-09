import unittest

from tally import report
from tally.parse import parse_log

LOG = """
2026-01-06 09:00-10:00 acme a
2026-01-05 09:00-09:30 acme b
2026-01-05 13:00-13:15 globex c
"""


class ByDayTest(unittest.TestCase):
    def test_by_day(self):
        self.assertEqual(
            report.render(parse_log(LOG), by="day"),
            "2026-01-05  0.75h\n2026-01-06  1.00h\ntotal       1.75h",
        )
