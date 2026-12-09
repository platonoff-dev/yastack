"""Data types shared by the gradebook modules."""

from dataclasses import dataclass


class GradebookError(Exception):
    """A problem with an input file. The message is shown to the user."""


@dataclass(frozen=True)
class Category:
    name: str
    weight: float
    drop_lowest: int = 0


@dataclass(frozen=True)
class Course:
    categories: tuple[Category, ...]
    # (letter, cutoff) pairs, highest cutoff first.
    scale: tuple[tuple[str, float], ...]

    def category(self, name):
        for cat in self.categories:
            if cat.name == name:
                return cat
        return None


@dataclass(frozen=True)
class Score:
    line: int
    student: str
    category: str
    item: str
    points: float
    max_points: float
    excused: bool = False
    missing: bool = False

    @property
    def percent(self):
        return self.points * 100 / self.max_points
