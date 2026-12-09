import unittest

from tests.helpers import make_course, run


class StudentViewTest(unittest.TestCase):
    def test_breakdown(self):
        d = make_course("s1,hw1,5\ns1,hw2,EX\ns1,hw3,9\ns1,mid,43\n")
        code, out, _ = run(d, "student", "s1")
        self.assertEqual(code, 0)
        lines = out.splitlines()
        self.assertEqual(lines[0], "s1  Ann")
        self.assertEqual(lines[1].split(), ["hw1", "homework", "5/10", "50.00%", "dropped"])
        self.assertEqual(lines[2].split(), ["hw2", "homework", "EX"])
        self.assertEqual(lines[3].split(), ["hw3", "homework", "9/10", "90.00%"])
        self.assertEqual(lines[4].split(), ["mid", "exams", "43/50", "86.00%"])
        self.assertEqual(lines[5], "final: 87.60 B+")

    def test_dropped_marker(self):
        d = make_course("s1,hw1,5\ns1,hw2,7\ns1,hw3,9\ns1,mid,40\n")
        _, out, _ = run(d, "student", "s1")
        self.assertTrue(out.splitlines()[1].endswith("dropped"))
        self.assertFalse(out.splitlines()[2].endswith("dropped"))

    def test_unknown_student(self):
        d = make_course("s1,mid,40\n")
        code, _, err = run(d, "student", "nobody")
        self.assertEqual(code, 2)
        self.assertIn("unknown student", err)


class ReportTest(unittest.TestCase):
    def test_report_lines(self):
        d = make_course("s1,hw1,9\ns1,mid,47\n")
        code, out, _ = run(d, "report")
        self.assertEqual(code, 0)
        lines = out.splitlines()
        self.assertEqual(lines[0], "Test Course")
        self.assertEqual(lines[2].split(), ["s1", "Ann", "92.40", "A-"])
        self.assertEqual(lines[3].split(), ["s2", "Bob", "-", "-"])


class ErrorTest(unittest.TestCase):
    def test_bad_score_names_line(self):
        d = make_course("s1,hw1,9\ns1,hw2,abc\n")
        code, _, err = run(d, "report")
        self.assertEqual(code, 2)
        self.assertIn("scores.csv:3: bad score 'abc'", err)

    def test_unknown_assignment_in_scores(self):
        d = make_course("s1,hw9,9\n")
        code, _, err = run(d, "report")
        self.assertEqual(code, 2)
        self.assertIn("unknown assignment 'hw9'", err)

    def test_duplicate_score(self):
        d = make_course("s1,hw1,9\ns1,hw1,8\n")
        code, _, err = run(d, "report")
        self.assertEqual(code, 2)
        self.assertIn("duplicate", err)

    def test_missing_course(self):
        code, _, err = run("/nonexistent/course", "report")
        self.assertEqual(code, 2)
        self.assertIn("no course.toml", err)


if __name__ == "__main__":
    unittest.main()
