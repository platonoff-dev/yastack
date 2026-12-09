"""marks command line."""

import argparse
import sys

from . import grading, render
from .course import CourseError, open_course
from .stats import assignment_stats


def fail(msg: str):
    print(f"marks: error: {msg}", file=sys.stderr)
    sys.exit(2)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="marks", description="Course gradebook.")
    parser.add_argument(
        "--course", default=".", help="course directory (default: current directory)"
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("report", help="final grades for every student")
    p = sub.add_parser("student", help="one student's breakdown")
    p.add_argument("id")
    p = sub.add_parser("stats", help="statistics for one assignment")
    p.add_argument("assignment")
    sub.add_parser("export", help="final grades as CSV")
    args = parser.parse_args(argv)

    try:
        book = open_course(args.course)
    except CourseError as e:
        fail(str(e))
    course = book.course
    if args.cmd == "report":
        sys.stdout.write(render.report(course, book.finals()))
    elif args.cmd == "student":
        st = course.student(args.id)
        if st is None:
            fail(f"unknown student {args.id!r}")
        lines = grading.breakdown(course, st.id)
        sys.stdout.write(render.student(st, lines, book.final(st.id)))
    elif args.cmd == "stats":
        if course.assignment(args.assignment) is None:
            fail(f"unknown assignment {args.assignment!r}")
        st = assignment_stats(course, args.assignment)
        sys.stdout.write(render.stats(course, args.assignment, st))
    elif args.cmd == "export":
        render.export(course, book.finals(), sys.stdout)
    return 0
