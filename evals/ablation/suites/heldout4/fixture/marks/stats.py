"""Class statistics printed by `marks stats`."""

import statistics

from . import fmt, grading


def summarize(course, scores, decimals=1):
    finals = []
    for items in grading.by_student(scores).values():
        final = grading.final_percent(course, items)
        if final is not None:
            finals.append(final)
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
    for final in finals:
        counts[grading.letter(course, final)] += 1
    lines += [f"{name}: {count}" for name, count in counts.items()]
    return lines
