import unittest

from tally import invoice, report
from tally.parse import parse_log

THREE_20 = "".join(f"2026-01-05 {h:02d}:00-{h:02d}:20 acme n\n" for h in (8, 9, 10))


class RoundingTest(unittest.TestCase):
    def test_report_sums_exact_minutes(self):
        self.assertEqual(report.render(parse_log(THREE_20)), "acme   1.00h\ntotal  1.00h")

    def test_invoice_sums_exact_minutes(self):
        self.assertEqual(invoice.invoice_lines(parse_log(THREE_20), 100), [("acme", 1.0, 100.0)])
