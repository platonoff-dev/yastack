"""marks command line."""

import argparse
import csv
import datetime as dt
import pathlib
import sys
import tomllib

from . import grading, render
from .model import Assignment, Category, Course, LatePolicy, Score, Student
from .stats import assignment_stats


def fail(msg: str):
    print(f"marks: error: {msg}", file=sys.stderr)
    sys.exit(2)


def read_rows(path: pathlib.Path, columns: list[str]):
    """Yield (line number, row) for each row of a CSV file with the given columns."""
    if not path.exists():
        fail(f"{path.name}: not found")
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = [c for c in columns if c not in (reader.fieldnames or [])]
        if missing:
            fail(f"{path.name}: missing column {missing[0]}")
        for row in reader:
            yield reader.line_num, row


def load_course(course_dir: pathlib.Path) -> Course:
    toml_path = course_dir / "course.toml"
    if not toml_path.exists():
        fail(f"{course_dir}: no course.toml")
    try:
        with toml_path.open("rb") as f:
            conf = tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        fail(f"course.toml: {e}")
    categories = {}
    for name, c in conf.get("categories", {}).items():
        categories[name] = Category(name, float(c["weight"]), int(c.get("drop_lowest", 0)))
    if not categories:
        fail("course.toml: no categories")

    students = []
    for _, row in read_rows(course_dir / "students.csv", ["id", "name"]):
        students.append(Student(row["id"].strip(), row["name"].strip()))

    assignments = []
    for n, row in read_rows(
        course_dir / "assignments.csv", ["id", "category", "max_points", "due"]
    ):
        if row["category"] not in categories:
            fail(f"assignments.csv:{n}: unknown category {row['category']!r}")
        try:
            max_points = float(row["max_points"])
            due = dt.date.fromisoformat(row["due"])
        except ValueError as e:
            fail(f"assignments.csv:{n}: {e}")
        assignments.append(Assignment(row["id"].strip(), row["category"], max_points, due))

    late = None
    if "late" in conf:
        try:
            late = LatePolicy(float(conf["late"]["per_day"]), int(conf["late"]["max_days"]))
        except (KeyError, TypeError, ValueError) as e:
            fail(f"course.toml: bad [late] table: {e}")

    course = Course(
        name=conf.get("name", course_dir.resolve().name),
        pass_mark=float(conf.get("pass_mark", 60)),
        categories=categories,
        students=students,
        assignments=assignments,
        late=late,
    )
    for n, row in read_rows(course_dir / "scores.csv", ["student", "assignment", "score"]):
        sid, aid, cell = row["student"].strip(), row["assignment"].strip(), row["score"].strip()
        if course.student(sid) is None:
            fail(f"scores.csv:{n}: unknown student {sid!r}")
        if course.assignment(aid) is None:
            fail(f"scores.csv:{n}: unknown assignment {aid!r}")
        if (sid, aid) in course.scores:
            fail(f"scores.csv:{n}: duplicate score for {sid} {aid}")
        if cell == "EX":
            course.scores[sid, aid] = Score(sid, aid, None, excused=True)
            continue
        try:
            points = float(cell)
        except ValueError:
            fail(f"scores.csv:{n}: bad score {cell!r}")
        days_late = 0
        submitted = (row.get("submitted") or "").strip()
        if submitted:
            try:
                days_late = (dt.date.fromisoformat(submitted) - course.assignment(aid).due).days
            except ValueError:
                fail(f"scores.csv:{n}: bad submitted date {submitted!r}")
        days_late = max(days_late, 0)
        if course.late is not None and days_late:
            points = course.late.apply(points, course.assignment(aid).max_points, days_late)
        course.scores[sid, aid] = Score(sid, aid, points, days_late=days_late)
    return course


def finals(course: Course) -> dict[str, float | None]:
    return {s.id: grading.final_grade(course, s.id) for s in course.students}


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

    course = load_course(pathlib.Path(args.course))
    if args.cmd == "report":
        sys.stdout.write(render.report(course, finals(course)))
    elif args.cmd == "student":
        st = course.student(args.id)
        if st is None:
            fail(f"unknown student {args.id!r}")
        lines = grading.breakdown(course, st.id)
        sys.stdout.write(render.student(st, lines, grading.final_grade(course, st.id)))
    elif args.cmd == "stats":
        if course.assignment(args.assignment) is None:
            fail(f"unknown assignment {args.assignment!r}")
        st = assignment_stats(course, args.assignment)
        sys.stdout.write(render.stats(course, args.assignment, st))
    elif args.cmd == "export":
        render.export(course, finals(course), sys.stdout)
    return 0
