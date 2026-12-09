import unittest

from tests.helpers import make_course, run


class BlankScoreTest(unittest.TestCase):
    def test_blank_cell_is_not_graded(self):
        d = make_course("s1,hw1,8\ns1,hw2,9\ns1,hw3,\ns1,mid,40\n")
        code, out, _ = run(d, "export")
        self.assertEqual(code, 0)
        # homework 80 and 90 -> drop 80 -> 90; exams 80; 36 + 48 = 84
        self.assertIn("s1,Ann,84.00,B", out)

    def test_blank_cell_shows_dash(self):
        d = make_course("s1,hw1,8\ns1,hw2,\n")
        _, out, _ = run(d, "student", "s1")
        self.assertEqual(out.splitlines()[2].split(), ["hw2", "homework", "-"])


if __name__ == "__main__":
    unittest.main()
