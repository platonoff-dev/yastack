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

    def test_exactly_on_budget_is_not_over(self):
        for log, limit in [
            ("2026-01-05 09:00-10:00 acme a\n2026-01-05 10:00-11:00 acme b\n", 2.0),
            ("2026-01-05 09:00-09:06 acme a\n2026-01-05 10:00-10:12 acme b\n", 0.3),
        ]:
            with self.subTest(limit=limit):
                self.assertNotIn("over", budget.render(parse_log(log), {"acme": limit}))
