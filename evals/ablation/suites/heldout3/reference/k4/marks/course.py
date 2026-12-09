"""Load a course directory and query its grades from Python."""

import csv
import datetime as dt
import os
import pathlib
import tomllib

from . import grading
from .letters import letter_for
from .model import Assignment, Category, Course, Score, Student


class CourseError(Exception):
    """A course directory is missing a file or has bad data."""


def read_rows(path: pathlib.Path, columns: list[str]):
    """Yield (line number, row) for each row of a CSV file with the given columns."""
    if not path.exists():
        raise CourseError(f"{path.name}: not found")
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = [c for c in columns if c not in (reader.fieldnames or [])]
        if missing:
            raise CourseError(f"{path.name}: missing column {missing[0]}")
        for row in reader:
            yield reader.line_num, row


def load_course(course_dir: str | os.PathLike) -> Course:
    course_dir = pathlib.Path(course_dir)
    toml_path = course_dir / "course.toml"
    if not toml_path.exists():
        raise CourseError(f"{course_dir}: no course.toml")
    try:
        with toml_path.open("rb") as f:
            conf = tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise CourseError(f"course.toml: {e}") from e
    categories = {}
    for name, c in conf.get("categories", {}).items():
        categories[name] = Category(name, float(c["weight"]), int(c.get("drop_lowest", 0)))
    if not categories:
        raise CourseError("course.toml: no categories")

    students = []
    for _, row in read_rows(course_dir / "students.csv", ["id", "name"]):
        students.append(Student(row["id"].strip(), row["name"].strip()))

    assignments = []
    for n, row in read_rows(
        course_dir / "assignments.csv", ["id", "category", "max_points", "due"]
    ):
        if row["category"] not in categories:
            raise CourseError(f"assignments.csv:{n}: unknown category {row['category']!r}")
        try:
            max_points = float(row["max_points"])
            due = dt.date.fromisoformat(row["due"])
        except ValueError as e:
            raise CourseError(f"assignments.csv:{n}: {e}") from e
        assignments.append(Assignment(row["id"].strip(), row["category"], max_points, due))

    course = Course(
        name=conf.get("name", course_dir.resolve().name),
        pass_mark=float(conf.get("pass_mark", 60)),
        categories=categories,
        students=students,
        assignments=assignments,
    )
    for n, row in read_rows(course_dir / "scores.csv", ["student", "assignment", "score"]):
        sid, aid, cell = row["student"].strip(), row["assignment"].strip(), row["score"].strip()
        if course.student(sid) is None:
            raise CourseError(f"scores.csv:{n}: unknown student {sid!r}")
        if course.assignment(aid) is None:
            raise CourseError(f"scores.csv:{n}: unknown assignment {aid!r}")
        if (sid, aid) in course.scores:
            raise CourseError(f"scores.csv:{n}: duplicate score for {sid} {aid}")
        if cell == "EX":
            course.scores[sid, aid] = Score(sid, aid, None, excused=True)
            continue
        try:
            points = float(cell)
        except ValueError:
            raise CourseError(f"scores.csv:{n}: bad score {cell!r}") from None
        course.scores[sid, aid] = Score(sid, aid, points)
    return course


class Gradebook:
    """A loaded course with grade queries."""

    def __init__(self, course: Course):
        self.course = course

    def students(self) -> list[str]:
        return [s.id for s in self.course.students]

    def _check(self, student_id: str) -> None:
        if self.course.student(student_id) is None:
            raise CourseError(f"unknown student {student_id!r}")

    def final(self, student_id: str) -> float | None:
        self._check(student_id)
        return grading.final_grade(self.course, student_id)

    def letter(self, student_id: str) -> str | None:
        final = self.final(student_id)
        return None if final is None else letter_for(final)

    def finals(self) -> dict[str, float | None]:
        return {sid: grading.final_grade(self.course, sid) for sid in self.students()}


def open_course(course_dir: str | os.PathLike) -> Gradebook:
    """Load a course directory. Raises CourseError on bad or missing data."""
    return Gradebook(load_course(course_dir))
