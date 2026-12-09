"""Per-assignment statistics."""

import statistics
from dataclasses import dataclass

from .grading import percent
from .model import Course


@dataclass
class AssignmentStats:
    graded: int
    mean: float | None = None
    median: float | None = None
    low: float | None = None
    high: float | None = None
    passing: int = 0


def assignment_stats(course: Course, assignment_id: str) -> AssignmentStats:
    a = course.assignment(assignment_id)
    pcts = []
    for st in course.students:
        s = course.score(st.id, a.id)
        if s is not None and not s.excused:
            pcts.append(percent(s, a))
    if not pcts:
        return AssignmentStats(graded=0)
    return AssignmentStats(
        graded=len(pcts),
        mean=statistics.fmean(pcts),
        median=statistics.median(pcts),
        low=min(pcts),
        high=max(pcts),
        passing=sum(1 for p in pcts if p >= course.pass_mark),
    )
