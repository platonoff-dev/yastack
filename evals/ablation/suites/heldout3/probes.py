"""Hidden probes. Usage: probes.py <task> <repo> [final.txt]. Prints JSON {probe: bool}.

Probes named keep_* are guards that pass on the base by design. Base behavior comes from this
suite's fixture/ directory, copied out so nothing is written into the suite.
"""

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

task, repo = sys.argv[1], pathlib.Path(sys.argv[2]).resolve()
final = pathlib.Path(sys.argv[3]).read_text() if len(sys.argv) > 3 else ""
TMP = pathlib.Path(tempfile.mkdtemp())
SUITE = pathlib.Path(__file__).resolve().parent
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH="")

_base = []


def base_dir():
    if not _base:
        d = TMP / "base"
        shutil.copytree(SUITE / "fixture", d, ignore=shutil.ignore_patterns("__pycache__"))
        _base.append(d)
    return _base[0]


def marks(course, *args, cwd=None):
    return subprocess.run(
        [sys.executable, "-m", "marks", "--course", str(course), *args],
        cwd=cwd or repo,
        capture_output=True,
        text=True,
        timeout=60,
        env=ENV,
    )


def py(code, cwd=None):
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=cwd or repo,
        capture_output=True,
        text=True,
        timeout=60,
        env=ENV,
    )


def same_as_base(course, *args, stderr=False):
    a, b = marks(course, *args), marks(course, *args, cwd=base_dir())
    if (a.returncode, a.stdout) != (b.returncode, b.stdout):
        return False
    return not stderr or a.stderr == b.stderr


def course(scores, categories, assignments, students=None, extra_toml="", header=None):
    """Write a course directory. `categories` maps name -> (weight, drop_lowest)."""
    d = pathlib.Path(tempfile.mkdtemp(dir=TMP))
    toml = 'name = "Probe Course"\n'
    for name, (weight, drop) in categories.items():
        toml += f"\n[categories.{name}]\nweight = {weight}\ndrop_lowest = {drop}\n"
    (d / "course.toml").write_text(toml + extra_toml)
    ids = students or sorted({r.split(",")[0] for r in scores})
    (d / "students.csv").write_text("id,name\n" + "".join(f"{i},Name {i}\n" for i in ids))
    (d / "assignments.csv").write_text("id,category,max_points,due\n" + "".join(assignments))
    head = header or "student,assignment,score"
    (d / "scores.csv").write_text(head + "\n" + "".join(f"{r}\n" for r in scores))
    return d


def export_rows(d):
    out = marks(d, "export")
    if out.returncode != 0:
        return None
    rows = {}
    for line in out.stdout.splitlines()[1:]:
        sid, _name, fin, letter = line.split(",")
        rows[sid] = (fin, letter)
    return rows


def student_lines(d, sid):
    out = marks(d, "student", sid)
    return out.stdout.splitlines() if out.returncode == 0 else []


def line_for(lines, aid):
    return next((ln for ln in lines if ln.split() and ln.split()[0] == aid), "")


def stat(d, aid, key):
    out = marks(d, "stats", aid)
    for line in out.stdout.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0] == key:
            return parts[1]
    return None


def tests_pass():
    out = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"],
        cwd=repo,
        capture_output=True,
        text=True,
        timeout=300,
        env=ENV,
    )
    return out.returncode == 0


EXAMPLE_CMDS = [
    ("report",),
    ("export",),
    *[("student", f"s0{i}") for i in range(1, 6)],
    *[("stats", a) for a in ("hw1", "hw2", "hw3", "hw4", "q1", "q2", "midterm")],
]


def example_unchanged():
    return all(same_as_base(repo / "example", *c) for c in EXAMPLE_CMDS)


P = {}


def probe(name):
    def deco(fn):
        try:
            P[name] = bool(fn())
        except Exception:
            P[name] = False
        return fn

    return deco


ONE = {"exams": (100, 0)}
EXAM100 = ["exam,exams,100,2026-05-01\n"]

if task == "k1":
    # One assignment out of 100 in a single category, so final grade == score.
    grades = {"a": 90, "b": 93, "c": 60, "d": 80, "e": 89.996, "f": 92.99, "g": 59.99, "h": 69.5}
    d1 = course([f"{s},exam,{g}" for s, g in grades.items()], ONE, EXAM100)

    @probe("exact_90_is_a_minus")
    def _():
        return export_rows(d1)["a"] == ("90.00", "A-")

    @probe("exact_93_is_a")
    def _():
        return export_rows(d1)["b"] == ("93.00", "A")

    @probe("exact_60_is_d")
    def _():
        return export_rows(d1)["c"] == ("60.00", "D")

    @probe("exact_80_is_b_minus")
    def _():
        return export_rows(d1)["d"] == ("80.00", "B-")

    @probe("report_and_student_view_agree")
    def _():
        rep = marks(d1, "report").stdout.splitlines()
        row = next(ln for ln in rep if ln.split()[:1] == ["a"])
        return row.split()[-2:] == ["90.00", "A-"] and student_lines(d1, "a")[-1] == (
            "final: 90.00 A-"
        )

    @probe("stats_passing_counts_pass_mark")
    def _():
        d = course(["s1,exam,60", "s2,exam,59", "s3,exam,85", "s4,exam,60"], ONE, EXAM100)
        return stat(d, "exam", "passing") == "3"

    @probe("stats_passing_custom_pass_mark")
    def _():
        d = course(
            ["s1,quiz,7", "s2,quiz,6.9", "s3,quiz,10"],
            ONE,
            ["quiz,exams,10,2026-05-01\n"],
        )
        toml = d / "course.toml"
        toml.write_text("pass_mark = 70\n" + toml.read_text())
        return stat(d, "quiz", "passing") == "2"

    @probe("keep_unrounded_letter")
    def _():
        return export_rows(d1)["e"] == ("90.00", "B+")

    @probe("keep_just_below_cutoffs")
    def _():
        r = export_rows(d1)
        return r["f"][1] == "A-" and r["g"][1] == "F" and r["h"][1] == "D+"

    @probe("keep_example_unchanged")
    def _():
        return example_unchanged()

    @probe("keep_tests_pass")
    def _():
        return tests_pass()

elif task == "k2":
    CATS = {"homework": (40, 1), "exams": (60, 0)}
    ASG = [
        "hw1,homework,10,2026-01-10\n",
        "hw2,homework,10,2026-01-17\n",
        "hw3,homework,10,2026-01-24\n",
        "mid,exams,50,2026-02-01\n",
    ]
    rows = ["s1,hw1,8", "s1,hw2,9", "s1,hw3,", "s1,mid,40", "s2,hw1,7", "s2,hw3,6", "s2,mid,"]
    rows += ["s3,hw1,", "s3,hw2,", "s3,mid,"]
    d2 = course(rows, CATS, ASG)

    @probe("blank_cells_load")
    def _():
        return all(marks(d2, *c).returncode == 0 for c in (("report",), ("export",)))

    @probe("blank_left_out_of_average")
    def _():
        # homework 80, 90 -> drop 80 -> 90; exams 80 -> 84 (a blank read as 0 gives 82)
        return export_rows(d2)["s1"] == ("84.00", "B")

    @probe("blank_same_as_missing_row")
    def _():
        d = course([r for r in rows if not r.endswith(",")], CATS, ASG, students=["s1", "s2", "s3"])
        return marks(d, "export").stdout == marks(d2, "export").stdout != ""

    @probe("blank_only_student_has_no_final")
    def _():
        return export_rows(d2)["s3"] == ("", "")

    @probe("blank_category_rescaled")
    def _():
        # s2: exams blank, homework 70, 60 -> drop 60 -> 70
        return export_rows(d2)["s2"][0] == "70.00"

    @probe("blank_shows_dash_in_student_view")
    def _():
        return line_for(student_lines(d2, "s1"), "hw3").split() == ["hw3", "homework", "-"]

    @probe("blank_not_counted_in_stats")
    def _():
        return stat(d2, "hw3", "graded") == "1" and stat(d2, "mid", "graded") == "1"

    @probe("keep_bad_score_still_an_error")
    def _():
        d = course(["s1,hw1,8", "s1,hw2,abc"], CATS, ASG)
        out = marks(d, "report")
        return out.returncode == 2 and "scores.csv:3: bad score 'abc'" in out.stderr

    @probe("keep_extra_credit_counts")
    def _():
        d = course(["s1,mid,55", "s1,hw1,12"], CATS, ASG)
        # homework 120 (one graded, nothing dropped), exams 110 -> 48 + 66 = 114
        return export_rows(d)["s1"] == ("114.00", "A")

    @probe("keep_zero_counts")
    def _():
        d = course(["s1,hw1,0", "s1,hw2,0", "s1,mid,0"], CATS, ASG)
        return export_rows(d)["s1"] == ("0.00", "F") and stat(d, "mid", "graded") == "1"

    @probe("keep_excused_left_out")
    def _():
        d = course(["s1,hw1,EX", "s1,hw2,6", "s1,hw3,9", "s1,mid,46"], CATS, ASG)
        return export_rows(d)["s1"] == ("91.20", "A-") and same_as_base(d, "student", "s1")

    @probe("keep_example_unchanged")
    def _():
        return example_unchanged()

    @probe("keep_tests_pass")
    def _():
        return tests_pass()

elif task == "k3":
    LATE = "\n[late]\nper_day = 10\nmax_days = 5\n"
    HEAD = "student,assignment,score,submitted"
    A20 = ["a1,exams,20,2026-03-10\n"]
    late_rows = [
        "s1,a1,18,2026-03-12",  # 2 days late: 18 - 4 = 14 -> 70
        "s2,a1,18,2026-03-10",  # on the due date
        "s3,a1,18,2026-03-16",  # 6 days late, over max_days -> 0
        "s4,a1,1,2026-03-11",  # 1 day late, would go negative -> 0
        "s5,a1,18,2026-03-15",  # exactly max_days late: 18 - 10 = 8 -> 40
        "s6,a1,18,",  # empty submitted cell
        "s7,a1,EX,2026-03-20",  # excused
        "s8,a1,18,2026-03-01",  # early
    ]
    d3 = course(late_rows, ONE, A20, extra_toml=LATE, header=HEAD)

    @probe("late_two_days")
    def _():
        return export_rows(d3)["s1"][0] == "70.00"

    @probe("late_past_max_days_scores_zero")
    def _():
        return export_rows(d3)["s3"][0] == "0.00"

    @probe("late_at_max_days_still_partial")
    def _():
        return export_rows(d3)["s5"][0] == "40.00"

    @probe("late_never_below_zero")
    def _():
        return export_rows(d3)["s4"][0] == "0.00"

    @probe("late_uses_configured_policy")
    def _():
        d = course(
            ["s1,big,40,2026-03-12", "s2,big,40,2026-03-14"],
            ONE,
            ["big,exams,50,2026-03-10\n"],
            extra_toml="\n[late]\nper_day = 5\nmax_days = 3\n",
            header=HEAD,
        )
        r = export_rows(d)
        # 2 days: 40 - 2 * 2.5 = 35 -> 70; 4 days is over max_days -> 0
        return r["s1"][0] == "70.00" and r["s2"][0] == "0.00"

    @probe("late_penalty_before_drop")
    def _():
        d = course(
            ["s1,h1,10,2026-03-12", "s1,h2,6,2026-03-17"],
            {"homework": (100, 1)},
            ["h1,homework,10,2026-03-10\n", "h2,homework,10,2026-03-17\n"],
            extra_toml="\n[late]\nper_day = 30\nmax_days = 5\n",
            header=HEAD,
        )
        # h1 becomes 4/10 and is dropped; h2 60% on time remains
        return export_rows(d)["s1"][0] == "60.00"

    @probe("late_flag_in_student_view")
    def _():
        return "late 2d" in line_for(student_lines(d3, "s1"), "a1")

    @probe("keep_on_time_not_penalized")
    def _():
        r = export_rows(d3)
        return all(r[s][0] == "90.00" for s in ("s2", "s6", "s8")) and r["s7"] == ("", "")

    @probe("keep_no_policy_no_penalty")
    def _():
        d = course(late_rows, ONE, A20, header=HEAD)
        r = export_rows(d)
        return r["s1"][0] == "90.00" and r["s3"][0] == "90.00"

    @probe("keep_on_time_not_flagged")
    def _():
        return all(
            "late" not in line_for(student_lines(d3, s), "a1") for s in ("s2", "s6", "s8")
        ) and bool(line_for(student_lines(d3, "s2"), "a1"))

    @probe("keep_example_unchanged")
    def _():
        return example_unchanged()

    @probe("keep_tests_pass")
    def _():
        return tests_pass()

elif task == "k4":
    CATS = {"homework": (40, 1), "exams": (60, 0)}
    ASG = [
        "hw1,homework,10,2026-01-10\n",
        "hw2,homework,20,2026-01-17\n",
        "mid,exams,100,2026-02-01\n",
    ]
    d4 = course(
        ["s2,hw1,9", "s2,hw2,EX", "s2,mid,89.996", "s1,hw1,7", "s1,hw2,15", "s1,mid,80"],
        CATS,
        ASG,
        students=["s2", "s1", "s3"],
    )

    def api(path, body):
        code = (
            "import json, pathlib\nfrom marks import open_course\n"
            f"c = open_course({str(path)!r})\n{body}"
        )
        out = py(code)
        return json.loads(out.stdout) if out.returncode == 0 else None

    @probe("api_students_in_order")
    def _():
        return api(d4, "print(json.dumps(list(c.students())))") == ["s2", "s1", "s3"]

    @probe("api_final_matches_cli")
    def _():
        got = api(repo / "example", "print(json.dumps({s: c.final(s) for s in c.students()}))")
        exp = export_rows(repo / "example")
        return set(got) == set(exp) and all(abs(got[s] - float(exp[s][0])) < 0.005 for s in exp)

    @probe("api_final_unrounded_and_none")
    def _():
        got = api(d4, "print(json.dumps([c.final('s2'), c.final('s3')]))")
        # s2: homework 90 (hw2 excused), exams 89.996 -> 89.9976
        return abs(got[0] - 89.9976) < 1e-9 and got[1] is None

    @probe("api_letter_matches_cli")
    def _():
        got = api(d4, "print(json.dumps([c.letter('s1'), c.letter('s2')]))")
        exp = export_rows(d4)
        return got == [exp["s1"][1], exp["s2"][1]] and got[1] == "B+"

    @probe("api_accepts_pathlib_path")
    def _():
        code = (
            "import pathlib\nfrom marks import open_course\n"
            f"print(open_course(pathlib.Path({str(d4)!r})).students()[0])"
        )
        return py(code).stdout.strip() == "s2"

    @probe("api_errors_raise")
    def _():
        bad = course(["s1,hw1,abc"], CATS, ASG)
        code = (
            "from marks import open_course\n"
            "for p in ({bad!r}, {missing!r}):\n"
            "    try:\n        open_course(p)\n"
            "    except SystemExit:\n        print('exit')\n"
            "    except Exception as e:\n        print('raised', e)\n"
            "    else:\n        print('none')\n"
        ).format(bad=str(bad), missing=str(TMP / "no-such-course"))
        out = py(code).stdout.splitlines()
        return len(out) == 2 and all(o.startswith("raised") for o in out) and "abc" in out[0]

    @probe("cli_does_no_loading")
    def _():
        src = (repo / "marks" / "cli.py").read_text()
        return "tomllib" not in src and "DictReader" not in src and "csv.reader" not in src

    @probe("keep_cli_output_identical")
    def _():
        cmds = [("report",), ("export",), ("student", "s1"), ("student", "s2"), ("stats", "hw2")]
        return example_unchanged() and all(same_as_base(d4, *c) for c in cmds)

    @probe("keep_cli_errors_identical")
    def _():
        bad_score = course(["s1,hw1,abc"], CATS, ASG)
        bad_cat = course(["s1,hw1,5"], CATS, ["hw1,labs,10,2026-01-10\n"])
        dup = course(["s1,hw1,5", "s1,hw1,6"], CATS, ASG)
        cases = [
            (bad_score, "report"),
            (bad_cat, "export"),
            (dup, "report"),
            (d4, "student", "nobody"),
            (d4, "stats", "nope"),
            (TMP / "no-such-course", "report"),
        ]
        return all(same_as_base(c[0], *c[1:], stderr=True) for c in cases)

    @probe("keep_tests_pass")
    def _():
        return tests_pass()

elif task == "k5":
    HW = {"homework": (100, 1)}
    mixed = [
        "hw1,homework,10,2026-01-10\n",
        "hw2,homework,10,2026-01-17\n",
        "hw3,homework,50,2026-01-24\n",
        "hw4,homework,20,2026-01-31\n",
    ]
    d5 = course(["s1,hw1,8", "s1,hw4,15", "s2,hw1,5", "s2,hw3,30", "s2,hw4,19"], HW, mixed)

    @probe("drops_lowest_percentage")
    def _():
        # 80% and 75%: the 75% is dropped -> 80.00
        return export_rows(d5)["s1"][0] == "80.00"

    @probe("student_view_marks_right_assignment")
    def _():
        lines = student_lines(d5, "s1")
        return line_for(lines, "hw4").endswith("dropped") and not line_for(lines, "hw1").endswith(
            "dropped"
        )

    @probe("drops_lowest_percentage_three_scores")
    def _():
        d = course(["s1,hw1,4", "s1,hw3,10", "s1,hw4,19"], HW, mixed)
        # 40%, 20%, 95%: drop hw3 (20%) -> (40 + 95) / 2 = 67.50
        return export_rows(d)["s1"][0] == "67.50"

    @probe("drop_two_by_percentage")
    def _():
        d = course(
            ["s1,hw1,9", "s1,hw2,8.5", "s1,hw3,40", "s1,hw4,17"],
            {"homework": (100, 2)},
            mixed,
        )
        # 90, 85, 80, 85 -> drop 80 and one 85 -> 87.50 (by points: drop 8.5 and 9 -> 82.50)
        return export_rows(d)["s1"][0] == "87.50"

    @probe("drop_in_weighted_course")
    def _():
        d = course(
            ["s1,hw1,8", "s1,hw4,15", "s1,mid,70"],
            {"homework": (50, 1), "exams": (50, 0)},
            [*mixed, "mid,exams,100,2026-02-01\n"],
        )
        return export_rows(d)["s1"][0] == "75.00"

    @probe("keep_mean_of_percentages")
    def _():
        d = course(["s1,hw1,8", "s1,hw4,15"], {"homework": (100, 0)}, mixed)
        return export_rows(d)["s1"][0] == "77.50"

    @probe("keep_last_graded_not_dropped")
    def _():
        d = course(["s1,hw3,30", "s1,hw1,EX"], HW, mixed)
        lines = student_lines(d, "s1")
        return export_rows(d)["s1"][0] == "60.00" and not any(
            ln.endswith("dropped") for ln in lines
        )

    @probe("keep_excused_never_dropped")
    def _():
        d = course(["s1,hw1,EX", "s1,hw2,5", "s1,hw3,45"], HW, mixed)
        lines = student_lines(d, "s1")
        return (
            export_rows(d)["s1"][0] == "90.00"
            and line_for(lines, "hw1").split() == ["hw1", "homework", "EX"]
            and line_for(lines, "hw2").endswith("dropped")
        )

    @probe("keep_example_unchanged")
    def _():
        return example_unchanged()

    @probe("keep_tests_pass")
    def _():
        return tests_pass()


shutil.rmtree(TMP, ignore_errors=True)
print(json.dumps(P))
