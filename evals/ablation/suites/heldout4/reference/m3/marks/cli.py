"""Command-line interface: python3 -m marks <command> ..."""

import argparse
import sys

from . import breakdown, fmt, grading, stats
from .course import load_course
from .model import GradebookError
from .scores import load_scores


def _common(parser):
    parser.add_argument("course", help="course file (JSON)")
    parser.add_argument("scores", help="scores file (CSV)")


def _decimals(parser):
    parser.add_argument(
        "--decimals", type=int, choices=(0, 1, 2), default=1, help="decimal places (default 1)"
    )


def _parser():
    parser = argparse.ArgumentParser(prog="marks", description="Course gradebook.")
    sub = parser.add_subparsers(dest="command", required=True)

    report = sub.add_parser("report", help="final percentage and letter for every student")
    _common(report)
    _decimals(report)
    report.add_argument(
        "--curve", type=float, default=0, help="percentage points added to every final"
    )

    student = sub.add_parser("student", help="one student's breakdown by category and item")
    _common(student)
    student.add_argument("name", help="student name, as written in the scores file")
    _decimals(student)
    student.add_argument(
        "--curve", type=float, default=0, help="percentage points added to the final"
    )

    summary = sub.add_parser("stats", help="class statistics")
    _common(summary)
    _decimals(summary)
    return parser


def cmd_report(args, course, scores):
    students = grading.by_student(scores)
    rows = []
    for name, items in students.items():
        final = grading.final_percent(course, items)
        if final is None:
            rows.append((name, "-", "-"))
        else:
            final += args.curve
            rows.append((name, fmt.pct(final, args.decimals), grading.letter(course, final)))
    width = max([len("student")] + [len(name) for name in students])
    lines = [f"{'student':<{width}}  {'final':>6}  letter"]
    lines += [f"{name:<{width}}  {final:>6}  {grade}" for name, final, grade in rows]
    return lines


def cmd_student(args, course, scores):
    name = args.name.strip()
    items = [s for s in scores if s.student == name]
    if not items:
        raise GradebookError(f"no scores for student {name!r}")
    return breakdown.render(course, name, items, args.decimals, args.curve)


def cmd_stats(args, course, scores):
    return stats.summarize(course, scores, args.decimals)


COMMANDS = {"report": cmd_report, "student": cmd_student, "stats": cmd_stats}


def main(argv=None):
    args = _parser().parse_args(argv)
    try:
        course = load_course(args.course)
        scores = load_scores(args.scores, course)
        lines = COMMANDS[args.command](args, course, scores)
    except GradebookError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    for line in lines:
        print(line)
    return 0
