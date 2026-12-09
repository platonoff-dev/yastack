import unittest

from tests.helpers import make_course, run


def final_of(out, student):
    for line in out.splitlines()[1:]:
        sid, _name, final, letter = line.split(",")
        if sid == student:
            return final, letter
    raise AssertionError(f"{student} not in export")


class GradingTest(unittest.TestCase):
    def test_weighted_final(self):
        d = make_course("s1,hw1,8\ns1,hw2,9\ns1,hw3,10\ns1,mid,40\n")
        code, out, _ = run(d, "export")
        self.assertEqual(code, 0)
        # homework drops 8 -> 95; exams 80; 0.4 * 95 + 0.6 * 80 = 86
        self.assertEqual(final_of(out, "s1"), ("86.00", "B"))

    def test_excused_is_left_out(self):
        d = make_course("s1,hw1,EX\ns1,hw2,6\ns1,hw3,9\ns1,mid,46\n")
        _, out, _ = run(d, "export")
        # homework 6 and 9 -> drop 6 -> 90; exams 92
        self.assertEqual(final_of(out, "s1"), ("91.20", "A-"))

    def test_missing_row_is_not_graded(self):
        d = make_course("s1,hw1,7\ns1,mid,40\n")
        _, out, _ = run(d, "export")
        # one homework: nothing dropped -> 70; exams 80; 28 + 48 = 76
        self.assertEqual(final_of(out, "s1"), ("76.00", "C"))

    def test_empty_category_weights_rescale(self):
        d = make_course("s1,mid,36\n")
        _, out, _ = run(d, "export")
        self.assertEqual(final_of(out, "s1"), ("72.00", "C-"))

    def test_nothing_graded_has_no_final(self):
        d = make_course("s1,mid,35\n")
        _, out, _ = run(d, "export")
        self.assertIn("s2,Bob,,", out)

    def test_zero_counts(self):
        d = make_course("s1,hw1,0\ns1,hw2,0\ns1,hw3,0\ns1,mid,48\n")
        _, out, _ = run(d, "export")
        self.assertEqual(final_of(out, "s1"), ("57.60", "F"))

    def test_extra_credit_counts(self):
        d = make_course("s1,mid,55\n")
        _, out, _ = run(d, "export")
        self.assertEqual(final_of(out, "s1"), ("110.00", "A"))


if __name__ == "__main__":
    unittest.main()
