import contextlib
import io
import json
import pathlib
import tempfile
import unittest

from marks.cli import main

COURSE = {
    "categories": {
        "homework": {"weight": 30, "drop_lowest": 1},
        "quizzes": {"weight": 20},
        "exams": {"weight": 50},
    }
}
SCORES = """student,category,item,score,max
ann,homework,hw1,9,10
ann,homework,hw2,6,10
ann,quizzes,q1,8,10
ann,exams,midterm,90,100
bo,homework,hw1,7,10
bo,homework,hw2,,10
bo,exams,midterm,EX,100
cy,exams,midterm,EX,100
"""


class CliTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)
        self.course = self.dir / "course.json"
        self.course.write_text(json.dumps(COURSE))
        self.scores = self.dir / "scores.csv"
        self.scores.write_text(SCORES)

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_report(self):
        code, out, _ = self.run_cli("report", str(self.course), str(self.scores))
        self.assertEqual(code, 0)
        self.assertEqual(
            out.splitlines(),
            [
                "student   final  letter",
                "ann        88.0  B",
                "bo         70.0  C",
                "cy            -  -",
            ],
        )

    def test_report_curve(self):
        _, out, _ = self.run_cli("report", str(self.course), str(self.scores), "--curve", "2")
        self.assertIn("ann        90.0  A", out.splitlines())

    def test_student(self):
        code, out, _ = self.run_cli("student", str(self.course), str(self.scores), "bo")
        self.assertEqual(code, 0)
        self.assertEqual(
            out.splitlines(),
            [
                "bo",
                "homework (30): 70.0",
                "  hw1 7/10 70.0",
                "  hw2 0/10 0.0 missing dropped",
                "quizzes (20): -",
                "exams (50): -",
                "  midterm excused",
                "final: 70.0 C",
            ],
        )

    def test_unknown_student(self):
        code, out, err = self.run_cli("student", str(self.course), str(self.scores), "dee")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("error: no scores for student 'dee'", err)

    def test_stats(self):
        _, out, _ = self.run_cli("stats", str(self.course), str(self.scores), "--decimals", "2")
        self.assertEqual(
            out.splitlines(),
            [
                "students: 2",
                "mean: 79.00",
                "median: 79.00",
                "min: 70.00",
                "max: 88.00",
                "A: 0",
                "B: 1",
                "C: 1",
                "D: 0",
                "F: 0",
            ],
        )

    def test_rounds_half_up(self):
        self.scores.write_text(
            "student,category,item,score,max\n"
            "eve,exams,final,84.25,100\n"
            "tom,exams,final,84.75,100\n"
            "ann,exams,final,84.125,100\n"
        )
        _, out, _ = self.run_cli("report", str(self.course), str(self.scores))
        self.assertIn("eve        84.3  B", out.splitlines())
        self.assertIn("tom        84.8  B", out.splitlines())
        _, out, _ = self.run_cli("report", str(self.course), str(self.scores), "--decimals", "0")
        self.assertIn("eve          84  B", out.splitlines())
        self.assertIn("tom          85  B", out.splitlines())
        _, out, _ = self.run_cli("report", str(self.course), str(self.scores), "--decimals", "2")
        self.assertIn("ann       84.13  B", out.splitlines())

    def test_bad_scores_file(self):
        self.scores.write_text("student,category,item,score,max\nann,labs,l1,9,10\n")
        code, _, err = self.run_cli("report", str(self.course), str(self.scores))
        self.assertEqual(code, 2)
        self.assertIn("error: line 2: unknown category: 'labs'", err)


if __name__ == "__main__":
    unittest.main()
