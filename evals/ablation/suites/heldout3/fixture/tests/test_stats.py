import unittest

from tests.helpers import make_course, run

STUDENTS = "id,name\ns1,Ann\ns2,Bob\ns3,Cy\ns4,Di\n"


class StatsTest(unittest.TestCase):
    def test_stats(self):
        d = make_course("s1,mid,40\ns2,mid,20\ns3,mid,EX\ns4,mid,45\n", students=STUDENTS)
        code, out, _ = run(d, "stats", "mid")
        self.assertEqual(code, 0)
        self.assertEqual(
            out.splitlines(),
            [
                "mid (exams, out of 50)",
                "graded   3",
                "mean     70.00%",
                "median   80.00%",
                "min      40.00%",
                "max      90.00%",
                "passing  2",
            ],
        )

    def test_nothing_graded(self):
        d = make_course("s1,mid,40\n")
        _, out, _ = run(d, "stats", "hw1")
        self.assertEqual(out.splitlines(), ["hw1 (homework, out of 10)", "graded   0"])

    def test_unknown_assignment(self):
        d = make_course("s1,mid,40\n")
        code, _, err = run(d, "stats", "nope")
        self.assertEqual(code, 2)
        self.assertIn("unknown assignment", err)


if __name__ == "__main__":
    unittest.main()
