import io
import pathlib
import tempfile
import unittest

from marks.course import parse_course
from marks.model import GradebookError
from marks.scores import load_scores, parse_scores

COURSE = parse_course({"categories": {"homework": {"weight": 30}, "exams": {"weight": 70}}})


def parse(text):
    return parse_scores(io.StringIO(text), COURSE)


class ParseScoresTest(unittest.TestCase):
    def test_basic_row(self):
        (s,) = parse("student,category,item,score,max\nann,homework,hw1,9,10\n")
        self.assertEqual(
            (s.line, s.student, s.item, s.points, s.max_points), (2, "ann", "hw1", 9, 10)
        )
        self.assertEqual(s.percent, 90)

    def test_columns_in_any_order_and_extra_columns(self):
        (s,) = parse("max,note,score,item,category,student\n20,late-ish,15,q1,exams,bo\n")
        self.assertEqual((s.student, s.category, s.points, s.max_points), ("bo", "exams", 15, 20))

    def test_decimal_and_extra_credit(self):
        a, b = parse(
            "student,category,item,score,max\nann,homework,hw1,7.5,10\nann,homework,hw2,11,10\n"
        )
        self.assertEqual(a.points, 7.5)
        self.assertEqual(b.percent, 110)

    def test_excused_and_missing(self):
        a, b = parse(
            "student,category,item,score,max\nann,homework,hw1,ex,10\nann,homework,hw2,,10\n"
        )
        self.assertTrue(a.excused)
        self.assertTrue(b.missing)
        self.assertEqual(b.points, 0)

    def test_trims_names(self):
        (s,) = parse("student,category,item,score,max\n  ann ,homework,hw1,9,10\n")
        self.assertEqual(s.student, "ann")

    def test_errors_name_the_line(self):
        cases = {
            "ann,quizzes,q1,9,10": "line 3: unknown category",
            "ann,homework,hw2,-1,10": "line 3: score must not be negative",
            "ann,homework,hw2,nine,10": "line 3: score is not a number",
            "ann,homework,hw2,9,0": "line 3: max must be positive",
        }
        for row, message in cases.items():
            with self.subTest(row=row), self.assertRaises(GradebookError) as cm:
                parse(f"student,category,item,score,max\nann,homework,hw1,9,10\n{row}\n")
            self.assertIn(message, str(cm.exception))

    def test_excel_byte_order_mark(self):
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d) / "scores.csv"
            path.write_bytes(
                b"\xef\xbb\xbfstudent,category,item,score,max\r\nZo\xc3\xab,homework,hw1,9,10\r\n"
            )
            (s,) = load_scores(path, COURSE)
        self.assertEqual((s.line, s.student, s.points), (2, "Zoë", 9))

    def test_missing_column(self):
        with self.assertRaises(GradebookError) as cm:
            parse("student,category,item,points,max\n")
        self.assertIn("missing column: score", str(cm.exception))


class ParseCourseTest(unittest.TestCase):
    def test_default_scale(self):
        course = parse_course({"categories": {"exams": {"weight": 1}}})
        self.assertEqual([letter for letter, _ in course.scale], ["A", "B", "C", "D"])

    def test_scale_sorted_by_cutoff(self):
        course = parse_course({"categories": {"exams": {"weight": 1}}, "scale": {"P": 50, "H": 85}})
        self.assertEqual(course.scale, (("H", 85.0), ("P", 50.0)))

    def test_bad_weight(self):
        for weight in (0, -2, "30", None, True):
            with self.subTest(weight=weight), self.assertRaises(GradebookError):
                parse_course({"categories": {"exams": {"weight": weight}}})

    def test_bad_drop_lowest(self):
        for drop in (-1, 1.5, "1"):
            with self.subTest(drop=drop), self.assertRaises(GradebookError):
                parse_course({"categories": {"exams": {"weight": 1, "drop_lowest": drop}}})


if __name__ == "__main__":
    unittest.main()
