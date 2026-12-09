import unittest

from tests.helpers import TOML, make_course, run

LATE = TOML + "\n[late]\nper_day = 10\nmax_days = 5\n"


def scores(rows):
    return "".join(f"{r}\n" for r in rows)


class LateWorkTest(unittest.TestCase):
    def course(self, rows, toml=LATE):
        d = make_course("", toml=toml)
        (d / "scores.csv").write_text("student,assignment,score,submitted\n" + scores(rows))
        return d

    def test_penalty_per_day(self):
        # mid is out of 50 and due 2026-02-01: 2 days late loses 2 * 5 points
        d = self.course(["s1,mid,45,2026-02-03"])
        _, out, _ = run(d, "export")
        self.assertIn("s1,Ann,70.00,", out)

    def test_on_due_date_is_on_time(self):
        d = self.course(["s1,mid,45,2026-02-01", "s2,mid,45,"])
        _, out, _ = run(d, "export")
        self.assertIn("s1,Ann,90.00,", out)
        self.assertIn("s2,Bob,90.00,", out)

    def test_too_late_scores_zero(self):
        d = self.course(["s1,mid,45,2026-02-07", "s2,mid,45,2026-02-06"])
        _, out, _ = run(d, "export")
        self.assertIn("s1,Ann,0.00,", out)
        self.assertIn("s2,Bob,40.00,", out)

    def test_never_below_zero(self):
        d = self.course(["s1,mid,3,2026-02-02"])
        _, out, _ = run(d, "export")
        self.assertIn("s1,Ann,0.00,", out)

    def test_no_policy_no_penalty(self):
        d = self.course(["s1,mid,45,2026-02-03"], toml=TOML)
        _, out, _ = run(d, "export")
        self.assertIn("s1,Ann,90.00,", out)

    def test_student_view_flags_late_work(self):
        d = self.course(["s1,hw1,9,2026-01-12", "s1,mid,45,2026-02-01"])
        _, out, _ = run(d, "student", "s1")
        lines = out.splitlines()
        self.assertIn("late 2d", lines[1])
        self.assertNotIn("late", lines[4])


if __name__ == "__main__":
    unittest.main()
