"""Course data as loaded from a course directory."""

import datetime as dt
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Category:
    name: str
    weight: float
    drop_lowest: int = 0


@dataclass(frozen=True)
class Assignment:
    id: str
    category: str
    max_points: float
    due: dt.date


@dataclass(frozen=True)
class Student:
    id: str
    name: str


@dataclass(frozen=True)
class Score:
    student: str
    assignment: str
    points: float | None
    excused: bool = False


@dataclass
class Course:
    name: str
    pass_mark: float
    categories: dict[str, Category]
    students: list[Student]
    assignments: list[Assignment]
    scores: dict[tuple[str, str], Score] = field(default_factory=dict)

    def student(self, student_id: str) -> Student | None:
        return next((s for s in self.students if s.id == student_id), None)

    def assignment(self, assignment_id: str) -> Assignment | None:
        return next((a for a in self.assignments if a.id == assignment_id), None)

    def score(self, student_id: str, assignment_id: str) -> Score | None:
        return self.scores.get((student_id, assignment_id))
