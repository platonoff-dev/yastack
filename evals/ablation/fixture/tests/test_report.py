import unittest

from tally import report
from tally.parse import parse_log

LOG = """
2026-01-05 09:00-10:30 acme importer
2026-01-05 11:00-11:15 globex call
"""


class ReportTest(unittest.TestCase):
    def test_render(self):
        self.assertEqual(
            report.render(parse_log(LOG)),
            "acme    1.50h\nglobex  0.25h\ntotal   1.75h",
        )

    def test_empty(self):
        self.assertEqual(report.render([]), "No entries.")
