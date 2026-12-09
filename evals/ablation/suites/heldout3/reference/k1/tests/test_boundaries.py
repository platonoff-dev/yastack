import unittest

from marks.letters import SCALE, letter_for
from tests.helpers import make_course, run


class BoundaryTest(unittest.TestCase):
    def test_cutoff_earns_the_letter(self):
        for cutoff, letter in SCALE:
            self.assertEqual(letter_for(cutoff), letter, cutoff)

    def test_just_below_cutoff(self):
        self.assertEqual(letter_for(89.996), "B+")
        self.assertEqual(letter_for(59.99), "F")

    def test_pass_mark_counts_as_passing(self):
        d = make_course("s1,mid,30\ns2,mid,29\n")
        _, out, _ = run(d, "stats", "mid")
        self.assertIn("passing  1", out.splitlines())


if __name__ == "__main__":
    unittest.main()
