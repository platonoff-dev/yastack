import unittest

from tests.helpers import make_course, run

ASSIGNMENTS = """id,category,max_points,due
hw1,homework,10,2026-01-10
hw2,homework,20,2026-01-17
mid,exams,50,2026-02-01
"""


class DropLowestTest(unittest.TestCase):
    def test_drops_lowest_percentage_not_points(self):
        d = make_course("s1,hw1,8.5\ns1,hw2,15\n", assignments=ASSIGNMENTS)
        _, out, _ = run(d, "student", "s1")
        lines = out.splitlines()
        self.assertFalse(lines[1].endswith("dropped"))
        self.assertTrue(lines[2].endswith("dropped"))
        self.assertEqual(lines[-1], "final: 85.00 B")


if __name__ == "__main__":
    unittest.main()
