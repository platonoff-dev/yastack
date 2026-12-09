import unittest

from tally import report
from tally.parse import parse_log


class CsvTest(unittest.TestCase):
    def test_csv(self):
        log = "2026-01-05 09:00-10:30 acme,inc a\n2026-01-05 11:00-11:15 globex b\n"
        self.assertEqual(
            report.render_csv(parse_log(log)),
            'project,hours\r\n"acme,inc",1.50\r\nglobex,0.25\r\ntotal,1.75\r\n',
        )
