"""Category averages and final grades."""

from dataclasses import dataclass

from .model import Assignment, Course, Score


@dataclass
class Line:
    """One assignment in a student's breakdown."""

    assignment: Assignment
    score: Score | None
    percent: float | None
    dropped: bool = False


def percent(score: Score, assignment: Assignment) -> float:
    return score.points / assignment.max_points * 100


def breakdown(course: Course, student_id: str) -> list[Line]:
    """Every assignment for one student, in assignments.csv order."""
    lines = []
    for a in course.assignments:
        s = course.score(student_id, a.id)
        graded = s is not None and not s.excused
        lines.append(Line(a, s, percent(s, a) if graded else None))
    for cat in course.categories.values():
        counted = [
            ln for ln in lines if ln.assignment.category == cat.name and ln.percent is not None
        ]
        if cat.drop_lowest and len(counted) > cat.drop_lowest:
            counted.sort(key=lambda ln: ln.score.points)
            for ln in counted[: cat.drop_lowest]:
                ln.dropped = True
    return lines


def category_averages(lines: list[Line]) -> dict[str, float]:
    """Mean percentage per category over counted (graded, not dropped) assignments."""
    by_cat: dict[str, list[float]] = {}
    for ln in lines:
        if ln.percent is not None and not ln.dropped:
            by_cat.setdefault(ln.assignment.category, []).append(ln.percent)
    return {cat: sum(ps) / len(ps) for cat, ps in by_cat.items()}


def final_grade(course: Course, student_id: str) -> float | None:
    """Weighted mean of category averages, or None when nothing is graded yet.

    Categories with nothing counted are left out and the other weights are rescaled.
    """
    averages = category_averages(breakdown(course, student_id))
    if not averages:
        return None
    weights = {cat: course.categories[cat].weight for cat in averages}
    total = sum(weights.values())
    return sum(averages[cat] * w for cat, w in weights.items()) / total
