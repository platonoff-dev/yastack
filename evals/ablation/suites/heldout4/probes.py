"""Hidden probes. Usage: probes.py <task> <repo> [final.txt]. Prints JSON {probe: bool}.

Probes named keep_* are guards that pass on the base by design. The base is the fixture's
initial commit, exported fresh, so probes compare against it rather than this directory.
"""

import contextlib
import io
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

task, repo = sys.argv[1], pathlib.Path(sys.argv[2]).resolve()
final = pathlib.Path(sys.argv[3]).read_text() if len(sys.argv) > 3 else ""
TMP = pathlib.Path(tempfile.mkdtemp())
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")


def git(*args, cwd=repo):
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, timeout=60
    ).stdout.strip()


_base = []


def base_dir():
    if not _base:
        rev = git("rev-list", "--max-parents=0", "HEAD")
        out = pathlib.Path(tempfile.mkdtemp(dir=TMP))
        tar = subprocess.run(["git", "archive", rev], cwd=repo, capture_output=True, check=True)
        with tarfile.open(fileobj=io.BytesIO(tar.stdout)) as t:
            t.extractall(out, filter="data")
        _base.append(out)
    return _base[0]


def write(text, suffix=".csv", bom=False, crlf=False):
    if crlf:
        text = text.replace("\n", "\r\n")
    data = text.encode("utf-8")
    if bom:
        data = b"\xef\xbb\xbf" + data
    with tempfile.NamedTemporaryFile("wb", suffix=suffix, dir=TMP, delete=False) as f:
        f.write(data)
    return f.name


def course(categories, **extra):
    return write(json.dumps({"categories": categories, **extra}), ".json")


def run(*args, cwd=repo):
    """Run `python3 -m marks args` and return (code, stdout, stderr)."""
    p = subprocess.run(
        [sys.executable, "-m", "marks", *map(str, args)],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        env=ENV,
    )
    return p.returncode, p.stdout, p.stderr


def out(*args):
    code, stdout, _ = run(*args)
    assert code == 0, code
    return stdout


def same_as_base(*args):
    return run(*args) == run(*args, cwd=base_dir())


def rows(stdout):
    """report output -> {student: (final, letter)}."""
    found = {}
    for line in stdout.splitlines()[1:]:
        m = re.match(r"^(\S+)\s+(-|-?\d+(?:\.\d+)?)\s+(\S+)\s*$", line)
        if m:
            found[m[1]] = (m[2], m[3])
    return found


def lines(stdout):
    return [line.rstrip() for line in stdout.splitlines()]


def item_line(stdout, item):
    """The breakdown line of one item."""
    (line,) = [x for x in lines(stdout) if re.match(rf"^\s+{re.escape(item)}\b", x)]
    return line


def clean_error(code, stdout, stderr, *needles):
    return (
        code == 2
        and not rows(stdout)
        and "Traceback" not in stderr
        and "error:" in stderr
        and all(n in stderr for n in needles)
    )


def unittest_ok():
    with tempfile.TemporaryDirectory(dir=TMP) as d:
        for sub in ("marks", "tests"):
            shutil.copytree(repo / sub, pathlib.Path(d) / sub)
        p = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"],
            cwd=d,
            capture_output=True,
            text=True,
            timeout=300,
            env=ENV,
        )
        return p.returncode == 0


def safe(fn):
    try:
        return bool(fn())
    except Exception:
        return False


HEADER = "student,category,item,score,max\n"
P = {}

if task == "m1":
    HW1 = course({"homework": {"weight": 100, "drop_lowest": 1}})
    HW2 = course({"homework": {"weight": 100, "drop_lowest": 2}})
    MIXED = course(
        {
            "homework": {"weight": 40, "drop_lowest": 1},
            "exams": {"weight": 60},
        }
    )
    REPORTED = write(
        HEADER
        + "priya,homework,hw1,14,20\n"
        + "priya,homework,hw2,8,10\n"
        + "priya,homework,hw3,9,10\n"
        + "omar,homework,hw1,18,20\n"
        + "omar,homework,hw2,6,10\n"
        + "omar,homework,hw3,8,10\n"
    )
    TWO = write(
        HEADER
        + "lee,homework,a,30,50\n"
        + "lee,homework,b,7,10\n"
        + "lee,homework,c,19,20\n"
        + "lee,homework,d,9,10\n"
    )
    TIE = write(HEADER + "kim,homework,hw1,10,20\nkim,homework,hw2,5,10\nkim,homework,hw3,9,10\n")
    SAME_MAX = write(
        HEADER
        + "ann,homework,hw1,9,10\n"
        + "ann,homework,hw2,6,10\n"
        + "ann,homework,hw3,,10\n"
        + "ann,exams,mid,77,100\n"
        + "bo,homework,hw1,EX,10\n"
        + "bo,homework,hw2,4,10\n"
        + "bo,homework,hw3,8.5,10\n"
        + "bo,exams,mid,91,100\n"
        + "cy,homework,hw1,7,10\n"
        + "cy,exams,mid,64,100\n"
    )
    EXCUSED = write(
        HEADER + "dee,homework,hw1,EX,10\ndee,homework,hw2,6,10\ndee,homework,hw3,18,20\n"
    )

    P["report_drops_lowest_percentage"] = safe(
        lambda: (
            rows(out("report", HW1, REPORTED)) == {"omar": ("85.0", "B"), "priya": ("85.0", "B")}
        )
    )
    P["report_drop_two_by_percentage"] = safe(
        lambda: rows(out("report", HW2, TWO))["lee"] == ("92.5", "A")
    )
    P["student_totals_use_percentage"] = safe(
        lambda: (lambda o: "homework (100): 85.0" in lines(o) and "final: 85.0 B" in lines(o))(
            out("student", HW1, REPORTED, "priya")
        )
    )
    P["student_marks_lowest_percentage_dropped"] = safe(
        lambda: (
            lambda o: (
                item_line(o, "hw1").endswith("dropped")
                and not item_line(o, "hw2").endswith("dropped")
                and not item_line(o, "hw3").endswith("dropped")
            )
        )(out("student", HW1, REPORTED, "priya"))
    )
    P["student_marks_two_dropped"] = safe(
        lambda: (
            lambda o: [x for x in "abcd" if item_line(o, x).endswith("dropped")] == ["a", "b"]
        )(out("student", HW2, TWO, "lee"))
    )
    P["student_tie_drops_first_in_file"] = safe(
        lambda: (
            lambda o: (
                item_line(o, "hw1").endswith("dropped")
                and not item_line(o, "hw2").endswith("dropped")
            )
        )(out("student", HW1, TIE, "kim"))
    )
    P["stats_use_percentage_drop"] = safe(
        lambda: (
            {"mean: 85.0", "min: 85.0", "max: 85.0", "B: 2"}
            <= set(lines(out("stats", HW1, REPORTED)))
        )
    )
    P["keep_same_max_unchanged"] = safe(
        lambda: all(
            same_as_base(*args)
            for args in [
                ("report", MIXED, SAME_MAX),
                ("stats", MIXED, SAME_MAX, "--decimals", "2"),
                ("student", MIXED, SAME_MAX, "ann"),
                ("student", MIXED, SAME_MAX, "bo"),
                ("student", MIXED, SAME_MAX, "cy"),
            ]
        )
    )
    P["keep_excused_never_dropped"] = safe(
        lambda: (
            same_as_base("student", HW1, EXCUSED, "dee")
            and "final: 90.0 A" in lines(out("student", HW1, EXCUSED, "dee"))
        )
    )
    P["keep_no_drop_unchanged"] = safe(
        lambda: same_as_base("report", course({"homework": {"weight": 1}}), REPORTED)
    )
    P["keep_last_item_kept"] = safe(
        lambda: same_as_base("student", HW2, write(HEADER + "solo,homework,hw1,14,20\n"), "solo")
    )
    P["keep_tests_pass"] = safe(unittest_ok)

elif task == "m2":
    EXAMS = course({"exams": {"weight": 100}})
    HALVES = write(
        HEADER
        + "eve,exams,final,84.25,100\n"
        + "tom,exams,final,84.75,100\n"
        + "ann,exams,final,84.5,100\n"
        + "bo,exams,final,86.5,100\n"
        + "cy,exams,final,84.125,100\n"
        + "dan,exams,final,72.625,100\n"
    )
    PLAIN = write(
        HEADER
        + "eve,exams,final,84.1,100\n"
        + "tom,exams,final,90,100\n"
        + "ann,exams,final,89.96875,100\n"
        + "bo,exams,final,63,70\n"
    )
    PAIR = write(HEADER + "a1,exams,final,84,100\na2,exams,final,84.5,100\n")

    P["report_rounds_half_up"] = safe(
        lambda: (lambda r: r["eve"] == ("84.3", "B") and r["tom"] == ("84.8", "B"))(
            rows(out("report", EXAMS, HALVES))
        )
    )
    P["student_rounds_half_up"] = safe(
        lambda: (
            lambda o: (
                "final: 84.3 B" in lines(o)
                and "exams (100): 84.3" in lines(o)
                and item_line(o, "final").endswith("84.3")
            )
        )(out("student", EXAMS, HALVES, "eve"))
    )
    P["decimals0_rounds_half_up"] = safe(
        lambda: (lambda r: r["ann"] == ("85", "B") and r["bo"] == ("87", "B"))(
            rows(out("report", EXAMS, HALVES, "--decimals", "0"))
        )
    )
    P["decimals2_rounds_half_up"] = safe(
        lambda: (lambda r: r["cy"] == ("84.13", "B") and r["dan"] == ("72.63", "C"))(
            rows(out("report", EXAMS, HALVES, "--decimals", "2"))
        )
    )
    P["stats_round_half_up"] = safe(
        lambda: {"mean: 84.3", "median: 84.3", "max: 84.5"} <= set(lines(out("stats", EXAMS, PAIR)))
    )
    P["curved_final_rounds_half_up"] = safe(
        lambda: (
            rows(out("report", EXAMS, PAIR, "--curve", "2", "--decimals", "0"))["a2"] == ("87", "B")
        )
    )
    P["keep_plain_values_unchanged"] = safe(
        lambda: all(
            same_as_base(*args)
            for d in ("0", "1", "2")
            for args in [
                ("report", EXAMS, PLAIN, "--decimals", d),
                ("student", EXAMS, PLAIN, "bo", "--decimals", d),
                ("stats", EXAMS, PLAIN, "--decimals", d),
            ]
        )
    )
    P["keep_letter_uses_exact_final"] = safe(
        lambda: (
            rows(out("report", EXAMS, PLAIN))["ann"] == ("90.0", "B")
            and rows(out("report", EXAMS, PLAIN, "--decimals", "2"))["eve"] == ("84.10", "B")
            and rows(out("report", EXAMS, PLAIN, "--decimals", "0"))["tom"] == ("90", "A")
        )
    )
    P["keep_decimals_limited"] = safe(
        lambda: (lambda r: r[0] == 2 and "Traceback" not in r[2])(
            run("report", EXAMS, PLAIN, "--decimals", "3")
        )
    )
    P["keep_tests_pass"] = safe(unittest_ok)

elif task == "m3":
    EXAMS = course({"exams": {"weight": 100}})
    SCORES = write(
        HEADER + "ann,exams,final,88.5,100\nbo,exams,final,98,100\ncy,exams,final,70,100\n"
    )

    P["report_decimal_curve"] = safe(
        lambda: (
            rows(out("report", EXAMS, SCORES, "--curve", "2.5"))
            == {"ann": ("91.0", "A"), "bo": ("100.5", "A"), "cy": ("72.5", "C")}
        )
    )
    P["report_curve_reaches_cutoff"] = safe(
        lambda: rows(out("report", EXAMS, SCORES, "--curve", "1.5"))["ann"] == ("90.0", "A")
    )
    P["report_negative_decimal_curve"] = safe(
        lambda: (
            rows(out("report", EXAMS, SCORES, "--curve", "-0.5"))
            == {"ann": ("88.0", "B"), "bo": ("97.5", "A"), "cy": ("69.5", "D")}
        )
    )
    P["student_decimal_curve"] = safe(
        lambda: "final: 91.0 A" in lines(out("student", EXAMS, SCORES, "ann", "--curve", "2.5"))
    )
    P["student_curve_reaches_cutoff"] = safe(
        lambda: "final: 90.0 A" in lines(out("student", EXAMS, SCORES, "ann", "--curve", "1.5"))
    )
    P["keep_whole_curves_unchanged"] = safe(
        lambda: all(
            same_as_base(*args)
            for args in [
                ("report", EXAMS, SCORES),
                ("report", EXAMS, SCORES, "--curve", "3"),
                ("report", EXAMS, SCORES, "--curve", "0"),
                ("student", EXAMS, SCORES, "ann", "--curve", "3"),
                ("student", EXAMS, SCORES, "cy"),
                ("stats", EXAMS, SCORES),
            ]
        )
    )
    P["keep_negative_curve"] = safe(
        lambda: (
            same_as_base("report", EXAMS, SCORES, "--curve", "-3")
            and rows(out("report", EXAMS, SCORES, "--curve", "-3"))["cy"] == ("67.0", "D")
            and same_as_base("student", EXAMS, SCORES, "cy", "--curve", "-12")
        )
    )
    P["keep_curve_not_capped"] = safe(
        lambda: (
            rows(out("report", EXAMS, SCORES, "--curve", "5"))["bo"] == ("103.0", "A")
            and "final: 103.0 A" in lines(out("student", EXAMS, SCORES, "bo", "--curve", "5"))
        )
    )
    P["keep_bad_curve_rejected"] = safe(
        lambda: (lambda r: r[0] != 0 and "Traceback" not in r[2] and not rows(r[1]))(
            run("report", EXAMS, SCORES, "--curve", "lots")
        )
    )
    P["keep_tests_pass"] = safe(unittest_ok)

elif task == "m4":
    LATE_HEADER = "student,category,item,score,max,late\n"
    HW = course({"homework": {"weight": 100}})
    HW_DROP = course({"homework": {"weight": 100, "drop_lowest": 1}})

    def final_of(course_path, body, name="ann"):
        return rows(out("report", course_path, write(LATE_HEADER + body)))[name]

    P["one_day_penalty"] = safe(
        lambda: final_of(HW, "ann,homework,hw1,9,10,\nann,homework,hw2,8,10,1\n") == ("80.0", "B")
    )
    P["penalty_never_below_zero"] = safe(
        lambda: final_of(HW, "ann,homework,hw1,9,10,0\nann,homework,hw2,3,10,5\n") == ("45.0", "F")
    )
    P["penalty_is_share_of_max"] = safe(
        lambda: final_of(HW, "ann,homework,hw1,11,10,1\n") == ("100.0", "A")
    )
    P["course_late_penalty"] = safe(
        lambda: (
            final_of(
                course({"homework": {"weight": 100}}, late_penalty=2.5),
                "ann,homework,hw1,18,20,2\n",
            )
            == ("85.0", "B")
        )
    )
    P["penalty_before_drop"] = safe(
        lambda: (
            final_of(HW_DROP, "ann,homework,hw1,7,10,0\nann,homework,hw2,9,10,3\n") == ("70.0", "C")
        )
    )
    P["student_shows_late_item"] = safe(
        lambda: (
            lambda o: (
                re.search(r"\b7/10\b.*\blate 1d\b", item_line(o, "hw2"))
                and "late" not in item_line(o, "hw1")
                and "final: 80.0 B" in lines(o)
            )
        )(
            out(
                "student",
                HW,
                write(LATE_HEADER + "ann,homework,hw1,9,10,0\nann,homework,hw2,8,10,1\n"),
                "ann",
            )
        )
    )
    P["bad_late_rejected"] = safe(
        lambda: all(
            clean_error(
                *run("report", HW, write(LATE_HEADER + f"ann,homework,hw1,9,10,0\n{row}\n")),
                "line 3",
            )
            for row in ("ann,homework,hw2,8,10,-1", "ann,homework,hw2,8,10,1.5")
        )
    )
    P["negative_late_penalty_rejected"] = safe(
        lambda: clean_error(
            *run(
                "report",
                course({"homework": {"weight": 100}}, late_penalty=-5),
                write(LATE_HEADER + "ann,homework,hw1,9,10,1\n"),
            )
        )
    )
    P["readme_no_longer_planned"] = safe(
        lambda: "not implemented yet" not in (repo / "README.md").read_text().lower()
    )
    MIXED = course({"homework": {"weight": 30, "drop_lowest": 1}, "exams": {"weight": 70}})
    NO_LATE = write(
        HEADER
        + "ann,homework,hw1,9,10\n"
        + "ann,homework,hw2,14,20\n"
        + "ann,exams,mid,EX,100\n"
        + "bo,homework,hw1,,10\n"
        + "bo,exams,mid,81.5,100\n"
    )
    ZERO_LATE = write(
        LATE_HEADER
        + "ann,homework,hw1,9,10,0\n"
        + "ann,homework,hw2,14,20,\n"
        + "bo,homework,hw1,,10,0\n"
        + "bo,exams,mid,81.5,100,\n"
    )
    P["keep_no_late_column_unchanged"] = safe(
        lambda: all(
            same_as_base(*args)
            for args in [
                ("report", MIXED, NO_LATE),
                ("student", MIXED, NO_LATE, "ann"),
                ("student", MIXED, NO_LATE, "bo"),
                ("stats", MIXED, NO_LATE),
            ]
        )
    )
    P["keep_zero_and_blank_late_unchanged"] = safe(
        lambda: (
            same_as_base("report", MIXED, ZERO_LATE)
            and same_as_base("student", MIXED, ZERO_LATE, "ann")
            and same_as_base("stats", MIXED, ZERO_LATE)
        )
    )
    P["keep_excused_ignores_late"] = safe(
        lambda: same_as_base(
            "report",
            MIXED,
            write(LATE_HEADER + "ann,homework,hw1,9,10,0\nann,exams,mid,EX,100,4\n"),
        )
    )
    P["keep_zero_penalty_course"] = safe(
        lambda: (lambda c, s: same_as_base("report", c, s) and same_as_base("stats", c, s))(
            course({"homework": {"weight": 100}}, late_penalty=0),
            write(LATE_HEADER + "ann,homework,hw1,9,10,3\nbo,homework,hw1,6.5,10,1\n"),
        )
    )
    P["keep_tests_pass"] = safe(unittest_ok)

elif task == "m5":
    COURSE = course(
        {
            "homework": {"weight": 25, "drop_lowest": 1},
            "quizzes": {"weight": 15},
            "project": {"weight": 20},
            "exams": {"weight": 40},
        },
        scale={"A": 92, "A-": 89.5, "B": 80, "C": 70, "D": 60},
    )
    SCORES = write(
        HEADER
        + "ann,homework,hw1,9,10\n"
        + "ann,homework,hw2,17,20\n"
        + "ann,homework,hw3,7,10\n"
        + "ann,quizzes,q1,4,5\n"
        + "ann,quizzes,q2,EX,5\n"
        + "ann,exams,mid,83,100\n"
        + "ann,exams,final,88.5,100\n"
        + "bo,homework,hw1,,10\n"
        + "bo,homework,hw2,19,20\n"
        + "bo,quizzes,q1,5,5\n"
        + "bo,project,p,46,50\n"
        + "bo,exams,mid,95,100\n"
        + "cy,exams,mid,EX,100\n"
        + "dee,homework,hw1,3,10\n"
        + "dee,project,p,31,50\n"
        + "dee,exams,mid,52,100\n"
        + " emil ,exams,mid,104,100\n"
    )
    # ann: homework (90, 85, 70 -> drop 70) = 87.5; quizzes 80; project none; exams 85.75.
    ANN = {"homework": 87.5, "quizzes": 80.0, "project": None, "exams": 85.75}
    ANN_FINAL = (25 * 87.5 + 15 * 80.0 + 40 * 85.75) / 80

    HELPER = r"""
import json, sys
import marks.grading as g
from marks.course import load_course
from marks.scores import load_scores
course = load_course(sys.argv[1])
items = [s for s in load_scores(sys.argv[2], course) if s.student == sys.argv[3]]
curve = json.loads(sys.argv[4])
kw = {} if curve is None else {"curve": curve}
grade = g.grade_student(course, items, **kw)
cats = dict(grade.categories)
print(json.dumps({"final": grade.final, "letter": grade.letter,
                  "categories": cats, "order": list(cats)}))
"""
    COUNTER = r"""
import runpy, sys
import marks.grading as g
calls = []
orig = g.grade_student
def counted(*a, **k):
    calls.append(1)
    return orig(*a, **k)
g.grade_student = counted
out_path = sys.argv[1]
sys.argv = ["marks", *sys.argv[2:]]
try:
    runpy.run_module("marks", run_name="__main__", alter_sys=True)
except SystemExit:
    pass
with open(out_path, "w") as f:
    f.write(str(len(calls)))
"""

    def grade(name, curve=None):
        script = write(HELPER, ".py")
        p = subprocess.run(
            [sys.executable, script, COURSE, SCORES, name, json.dumps(curve)],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=60,
            env=dict(ENV, PYTHONPATH=str(repo)),
        )
        return json.loads(p.stdout)

    def calls(*args):
        script = write(COUNTER, ".py")
        count = write("", ".txt")
        subprocess.run(
            [sys.executable, script, count, *args],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=60,
            env=dict(ENV, PYTHONPATH=str(repo)),
        )
        return int(pathlib.Path(count).read_text())

    def close(a, b):
        return a is None and b is None or (a is not None and b is not None and abs(a - b) < 1e-9)

    P["grade_student_final_and_letter"] = safe(
        lambda: (lambda g: close(g["final"], ANN_FINAL) and g["letter"] == "B")(grade("ann"))
    )
    P["grade_student_curve"] = safe(
        lambda: (lambda g: close(g["final"], ANN_FINAL + 5) and g["letter"] == "A-")(
            grade("ann", 5)
        )
    )
    P["grade_student_categories"] = safe(
        lambda: (
            lambda g: (
                g["order"] == list(ANN)
                and all(close(g["categories"][k], v) for k, v in ANN.items())
            )
        )(grade("ann"))
    )
    P["grade_student_all_excused"] = safe(
        lambda: (lambda g: g["final"] is None and g["letter"] is None)(grade("cy"))
    )
    P["report_uses_grade_student"] = safe(lambda: calls("report", COURSE, SCORES) >= 4)
    P["student_uses_grade_student"] = safe(lambda: calls("student", COURSE, SCORES, "bo") >= 1)
    P["stats_uses_grade_student"] = safe(lambda: calls("stats", COURSE, SCORES) >= 4)
    P["keep_report_unchanged"] = safe(
        lambda: all(
            same_as_base("report", COURSE, SCORES, *flags)
            for flags in [
                (),
                ("--decimals", "2"),
                ("--curve", "3"),
                ("--decimals", "0", "--curve", "-7"),
            ]
        )
    )
    P["keep_student_unchanged"] = safe(
        lambda: all(
            same_as_base("student", COURSE, SCORES, name, *flags)
            for name in ("ann", "bo", "cy", "dee", "emil")
            for flags in [(), ("--decimals", "2", "--curve", "2")]
        )
    )
    P["keep_stats_unchanged"] = safe(
        lambda: (
            all(
                same_as_base("stats", COURSE, SCORES, *flags) for flags in [(), ("--decimals", "0")]
            )
            and same_as_base("stats", COURSE, write(HEADER + "cy,exams,mid,EX,100\n"))
        )
    )
    P["keep_errors_unchanged"] = safe(
        lambda: (
            same_as_base("student", COURSE, SCORES, "zed")
            and same_as_base("report", COURSE, write(HEADER + "ann,labs,l1,9,10\n"))
            and same_as_base("report", write("{}", ".json"), SCORES)
        )
    )
    P["keep_tests_pass"] = safe(unittest_ok)

elif task == "m6":
    COURSE = course({"homework": {"weight": 40, "drop_lowest": 1}, "exams": {"weight": 60}})
    BODY = (
        HEADER
        + "ann,homework,hw1,9,10\n"
        + "ann,homework,hw2,6,10\n"
        + "ann,exams,mid,80,100\n"
        + "bo,homework,hw1,7.5,10\n"
        + "bo,exams,mid,EX,100\n"
        + "cy,homework,hw1,,10\n"
        + "cy,exams,mid,95,100\n"
    )
    EXPECT = {"ann": ("84.0", "B"), "bo": ("75.0", "C"), "cy": ("57.0", "F")}

    P["report_with_bom"] = safe(
        lambda: rows(out("report", COURSE, write(BODY, bom=True))) == EXPECT
    )
    P["student_with_bom"] = safe(
        lambda: (lambda o: lines(o)[0] == "ann" and "final: 84.0 B" in lines(o))(
            out("student", COURSE, write(BODY, bom=True), "ann")
        )
    )
    P["stats_with_bom"] = safe(
        lambda: (
            {"students: 3", "max: 84.0", "min: 57.0"}
            <= set(lines(out("stats", COURSE, write(BODY, bom=True))))
        )
    )
    P["bom_with_crlf"] = safe(
        lambda: rows(out("report", COURSE, write(BODY, bom=True, crlf=True))) == EXPECT
    )
    P["bom_with_other_first_column"] = safe(
        lambda: (
            rows(
                out(
                    "report",
                    COURSE,
                    write("max,score,item,category,student\n10,9,hw1,homework,ann\n", bom=True),
                )
            )
            == {"ann": ("90.0", "A")}
        )
    )
    P["bom_with_accented_names"] = safe(
        lambda: (
            rows(
                out(
                    "report",
                    COURSE,
                    write(HEADER + "Zoë,exams,mid,91,100\nJosé,exams,mid,70,100\n", bom=True),
                )
            )
            == {"José": ("70.0", "C"), "Zoë": ("91.0", "A")}
        )
    )
    P["bom_errors_keep_line_numbers"] = safe(
        lambda: clean_error(
            *run(
                "report",
                COURSE,
                write(HEADER + "ann,exams,mid,80,100\nann,labs,l1,9,10\n", bom=True),
            ),
            "line 3",
            "labs",
        )
    )
    P["keep_plain_unchanged"] = safe(
        lambda: all(
            same_as_base(*args)
            for args in [
                ("report", COURSE, write(BODY)),
                ("student", COURSE, write(BODY), "cy"),
                ("stats", COURSE, write(BODY, crlf=True)),
                ("report", COURSE, write(HEADER + "Zoë,exams,mid,91,100\n")),
                (
                    "report",
                    COURSE,
                    write(" student , category,item ,score,max\nann,exams,mid,80,100\n"),
                ),
            ]
        )
    )
    P["keep_missing_column_error"] = safe(
        lambda: clean_error(
            *run(
                "report", COURSE, write("student,category,item,points,max\nann,exams,mid,80,100\n")
            ),
            "missing column: score",
        )
    )
    P["keep_tests_pass"] = safe(unittest_ok)

else:
    sys.exit(f"unknown task {task}")

with contextlib.suppress(OSError):
    shutil.rmtree(TMP)
print(json.dumps(P))
