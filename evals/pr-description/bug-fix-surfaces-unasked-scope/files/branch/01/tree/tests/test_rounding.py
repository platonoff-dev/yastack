import unittest

from tally import report
from tally.parse import parse_log

THREE_20 = "".join(f"2026-01-05 {h:02d}:00-{h:02d}:20 acme n\n" for h in (8, 9, 10))


class RoundingTest(unittest.TestCase):
    def test_report_sums_exact_minutes(self):
        self.assertEqual(report.render(parse_log(THREE_20)), "acme   1.00h\ntotal  1.00h")
