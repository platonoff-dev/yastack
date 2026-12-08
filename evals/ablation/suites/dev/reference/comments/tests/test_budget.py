import unittest

from tally import budget
from tally.parse import parse_log

LOG = """
2026-01-05 09:00-10:30 acme importer
2026-01-05 11:00-11:15 globex call
"""


class BudgetTest(unittest.TestCase):
    def test_parse_budget(self):
        self.assertEqual(budget.parse_budget("acme=1.5"), ("acme", 1.5))

    def test_rejects_bad_budgets(self):
        for spec in ["acme", "=2", "acme=lots", "acme=0", "acme=-1"]:
            with self.subTest(spec=spec), self.assertRaises(budget.BudgetError):
                budget.parse_budget(spec)

    def test_render(self):
        self.assertEqual(
            budget.render(parse_log(LOG), {"acme": 2.0, "globex": 0.2, "initech": 1.0}),
            "acme     1.50h of 2.00h   75%\n"
            "globex   0.25h of 0.20h  125% over\n"
            "initech  0.00h of 1.00h    0%",
        )

    def test_parse_budget_file(self):
        text = "# budgets\n\nacme=2\nglobex=0.5\nacme=3\n"
        self.assertEqual(budget.parse_budget_file(text), {"acme": 3.0, "globex": 0.5})

    def test_budget_file_rejects_bad_line(self):
        with self.assertRaises(budget.BudgetError):
            budget.parse_budget_file("acme=2\nglobex=lots\n")
