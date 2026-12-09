import unittest

from marks import CourseError, open_course
from tests.helpers import make_course


class ApiTest(unittest.TestCase):
    def test_open_course(self):
        book = open_course(str(make_course("s1,hw1,9\ns1,mid,47\n")))
        self.assertEqual(book.students(), ["s1", "s2"])
        self.assertAlmostEqual(book.final("s1"), 92.4)
        self.assertEqual(book.letter("s1"), "A-")
        self.assertIsNone(book.final("s2"))

    def test_bad_data_raises(self):
        with self.assertRaisesRegex(CourseError, r"scores.csv:2: bad score 'abc'"):
            open_course(make_course("s1,hw1,abc\n"))


if __name__ == "__main__":
    unittest.main()
