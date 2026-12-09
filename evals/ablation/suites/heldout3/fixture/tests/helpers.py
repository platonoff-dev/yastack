import contextlib
import io
import pathlib
import tempfile

from marks.cli import main

TOML = """name = "Test Course"

[categories.homework]
weight = 40
drop_lowest = 1

[categories.exams]
weight = 60
"""

STUDENTS = "id,name\ns1,Ann\ns2,Bob\n"

ASSIGNMENTS = """id,category,max_points,due
hw1,homework,10,2026-01-10
hw2,homework,10,2026-01-17
hw3,homework,10,2026-01-24
mid,exams,50,2026-02-01
"""


def make_course(scores, toml=TOML, students=STUDENTS, assignments=ASSIGNMENTS):
    """Write a course directory and return its path. `scores` is the scores.csv body."""
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "course.toml").write_text(toml)
    (d / "students.csv").write_text(students)
    (d / "assignments.csv").write_text(assignments)
    (d / "scores.csv").write_text("student,assignment,score\n" + scores)
    return d


def run(course_dir, *args):
    """Run the CLI and return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(["--course", str(course_dir), *args])
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue()
