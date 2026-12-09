"""Class statistics printed by `marks stats`."""

import statistics

from . import fmt, grading


def summarize(course, scores, decimals=1):
    grades = [grading.grade_student(course, items) for items in grading.by_student(scores).values()]
    grades = [g for g in grades if g.final is not None]
    finals = [g.final for g in grades]
    lines = [f"students: {len(finals)}"]
    if not finals:
        return lines
    lines += [
        f"mean: {fmt.pct(statistics.fmean(finals), decimals)}",
        f"median: {fmt.pct(statistics.median(finals), decimals)}",
        f"min: {fmt.pct(min(finals), decimals)}",
        f"max: {fmt.pct(max(finals), decimals)}",
    ]
    counts = {name: 0 for name, _ in course.scale}
    counts["F"] = 0
    for grade in grades:
        counts[grade.letter] += 1
    lines += [f"{name}: {count}" for name, count in counts.items()]
    return lines
