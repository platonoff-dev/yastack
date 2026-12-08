from tests.test_cli import CliTest


class RecurTest(CliTest):
    def done(self, text, *ids):
        self.write(text)
        code, out = self.todo("done", *(ids or ("1",)))
        return code, out, self.path.read_text().splitlines()

    def test_weekly_from_completion_keeps_priority(self):
        _, out, lines = self.done("(B) 2026-03-01 water plants due:2026-03-05 rec:1w\n")
        self.assertEqual(
            lines[0], "x 2026-03-10 2026-03-01 water plants due:2026-03-05 rec:1w pri:B"
        )
        self.assertEqual(lines[1], "(B) 2026-03-10 water plants due:2026-03-17 rec:1w")
        self.assertIn("Recurs as 2: " + lines[1], out)

    def test_strict_month_end_and_leap_day(self):
        self.assertIn("due:2026-02-28", self.done("a due:2026-01-31 rec:+1m\n")[2][1])
        self.assertIn("due:2025-02-28", self.done("a due:2024-02-29 rec:+1y\n")[2][1])

    def test_threshold(self):
        line = self.done("a due:2026-03-05 t:2026-03-03 rec:1w\n")[2][1]
        self.assertIn("due:2026-03-17", line)
        self.assertIn("t:2026-03-15", line)
        line = self.done("a t:2026-03-08 rec:2w\n")[2][1]
        self.assertIn("t:2026-03-22", line)
        self.assertIn("due:2026-03-24", line)

    def test_invalid_rec_changes_nothing(self):
        code, _, lines = self.done("ok rec:1d\nbad rec:0w\n", "1", "2")
        self.assertEqual(code, 1)
        self.assertEqual(lines, ["ok rec:1d", "bad rec:0w"])


del CliTest
