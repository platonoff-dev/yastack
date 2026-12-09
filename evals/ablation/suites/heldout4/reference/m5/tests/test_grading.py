import unittest

from marks import grading
from marks.course import parse_course
from marks.model import Score

COURSE = parse_course(
    {
        "categories": {
            "homework": {"weight": 30, "drop_lowest": 1},
            "quizzes": {"weight": 20},
            "exams": {"weight": 50},
        }
    }
)
HOMEWORK = COURSE.category("homework")


def score(category, item, points, max_points=10, line=2, **kw):
    return Score(line, "ann", category, item, points, max_points, **kw)


class GradingTest(unittest.TestCase):
    def test_drops_lowest(self):
        items = [score("homework", "hw1", 9, line=2), score("homework", "hw2", 6, line=3)]
        self.assertEqual(grading.kept_items(HOMEWORK, items), items[:1])
        self.assertEqual(grading.category_percent(HOMEWORK, items), 90)

    def test_never_drops_last_item(self):
        items = [score("homework", "hw1", 4)]
        self.assertEqual(grading.category_percent(HOMEWORK, items), 40)

    def test_excused_left_out(self):
        items = [
            score("homework", "hw1", 8, line=2),
            score("homework", "hw2", 0, line=3, excused=True),
        ]
        self.assertEqual(grading.category_percent(HOMEWORK, items), 80)

    def test_missing_counts_as_zero(self):
        items = [
            score("homework", "hw1", 8, line=2),
            score("homework", "hw2", 6, line=3),
            score("homework", "hw3", 0, line=4, missing=True),
        ]
        self.assertEqual(grading.category_percent(HOMEWORK, items), 70)

    def test_weighted_final(self):
        items = [
            score("homework", "hw1", 10, line=2),
            score("quizzes", "q1", 5, line=3),
            score("exams", "final", 80, 100, line=4),
        ]
        self.assertAlmostEqual(grading.final_percent(COURSE, items), 80)

    def test_missing_category_reweights(self):
        items = [score("homework", "hw1", 10, line=2), score("exams", "final", 60, 100, line=3)]
        self.assertAlmostEqual(grading.final_percent(COURSE, items), (30 * 100 + 50 * 60) / 80)

    def test_all_excused_has_no_final(self):
        items = [score("exams", "final", 0, 100, excused=True)]
        self.assertIsNone(grading.final_percent(COURSE, items))

    def test_grade_student(self):
        items = [score("homework", "hw1", 10, line=2), score("exams", "final", 85, 100, line=3)]
        grade = grading.grade_student(COURSE, items)
        self.assertEqual(list(grade.categories), ["homework", "quizzes", "exams"])
        self.assertEqual(grade.categories["homework"], 100)
        self.assertIsNone(grade.categories["quizzes"])
        self.assertAlmostEqual(grade.final, (30 * 100 + 50 * 85) / 80)
        self.assertEqual(grade.letter, "A")
        curved = grading.grade_student(COURSE, items, curve=-5)
        self.assertAlmostEqual(curved.final, grade.final - 5)
        self.assertEqual(curved.letter, "B")

    def test_grade_student_all_excused(self):
        grade = grading.grade_student(COURSE, [score("exams", "final", 0, 100, excused=True)])
        self.assertEqual((grade.final, grade.letter), (None, None))

    def test_letter_cutoffs(self):
        self.assertEqual(grading.letter(COURSE, 90), "A")
        self.assertEqual(grading.letter(COURSE, 89.99), "B")
        self.assertEqual(grading.letter(COURSE, 12), "F")
        self.assertEqual(grading.letter(COURSE, 104), "A")


if __name__ == "__main__":
    unittest.main()
