import unittest

from tally import invoice
from tally.parse import parse_log


class InvoiceTest(unittest.TestCase):
    def test_lines(self):
        entries = parse_log("2026-01-05 09:00-10:30 acme importer\n")
        self.assertEqual(invoice.invoice_lines(entries, 100), [("acme", 1.5, 150.0)])

    def test_empty(self):
        self.assertEqual(invoice.render([], 100), "No entries.")
