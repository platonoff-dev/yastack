"""Text and CSV output."""

import csv

from .grading import Line
from .letters import letter_for
from .model import Course, Student
from .stats import AssignmentStats


def fmt_final(final: float | None) -> str:
    return "-" if final is None else f"{final:.2f}"


def fmt_letter(final: float | None) -> str:
    return "-" if final is None else letter_for(final)


def report(course: Course, finals: dict[str, float | None]) -> str:
    out = [course.name, f"{'ID':<6}{'NAME':<22}{'FINAL':>6}  LETTER"]
    for s in course.students:
        f = finals[s.id]
        out.append(f"{s.id:<6}{s.name:<22}{fmt_final(f):>6}  {fmt_letter(f)}")
    return "\n".join(out) + "\n"


def student(st: Student, lines: list[Line], final: float | None) -> str:
    out = [f"{st.id}  {st.name}"]
    for ln in lines:
        a = ln.assignment
        if ln.score is None:
            pts, pct = "-", ""
        elif ln.score.excused:
            pts, pct = "EX", ""
        else:
            pts, pct = f"{ln.score.points:g}/{a.max_points:g}", f"{ln.percent:.2f}%"
        row = f"{a.id:<8}{a.category:<12}{pts:>10}{pct:>9}"
        if ln.score is not None and ln.score.days_late > 0:
            row += f"  late {ln.score.days_late}d"
        if ln.dropped:
            row += "  dropped"
        out.append(row.rstrip())
    out.append(f"final: {fmt_final(final)} {fmt_letter(final)}")
    return "\n".join(out) + "\n"


def stats(course: Course, assignment_id: str, st: AssignmentStats) -> str:
    a = course.assignment(assignment_id)
    out = [f"{a.id} ({a.category}, out of {a.max_points:g})", f"{'graded':<9}{st.graded}"]
    if st.graded:
        out += [
            f"{'mean':<9}{st.mean:.2f}%",
            f"{'median':<9}{st.median:.2f}%",
            f"{'min':<9}{st.low:.2f}%",
            f"{'max':<9}{st.high:.2f}%",
            f"{'passing':<9}{st.passing}",
        ]
    return "\n".join(out) + "\n"


def export(course: Course, finals: dict[str, float | None], stream) -> None:
    w = csv.writer(stream, lineterminator="\n")
    w.writerow(["student", "name", "final", "letter"])
    for s in course.students:
        f = finals[s.id]
        w.writerow(
            [s.id, s.name, "" if f is None else f"{f:.2f}", "" if f is None else letter_for(f)]
        )
