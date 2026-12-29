#!/usr/bin/env python3
"""Grade the checkout of a team eval run with hidden probes.

Usage: grade.py <both-release|todo-release|marks-release|decimal-curve> <repo>
Prints JSON {probe: bool}.

The two release cases ask for every task of an ablation suite at once, so they reuse its probes.
CONFLICTS lists the guards that a correct combined change must break: each one compares against the
old behavior of a part another item changes. The joint.* probes cover the places where items meet.
"""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

SUITES = pathlib.Path(__file__).resolve().parent.parent / "ablation/suites"
CASES = {
    "todo-release": ("hard", ["names", "recur", "dates", "rewrite"]),
    "marks-release": ("heldout4", ["m1", "m2", "m3", "m4", "m5", "m6"]),
    "decimal-curve": ("heldout4", ["m3"]),
}
CONFLICTS = {
    "names.keep_base_tests_pass",
    "recur.keep_base_tests_pass",
    "rewrite.keep_base_tests_pass",
    "dates.keep_edits_same",
    "m4.keep_no_late_column_unchanged",
    "m4.keep_zero_and_blank_late_unchanged",
    # These need float percentages. An exact type is a fair way to round half up, so joint probes
    # that take any number replace them.
    "m5.grade_student_final_and_letter",
    "m5.grade_student_curve",
    "m5.grade_student_categories",
}
GRADE_STUDENT = """
import sys
from marks.course import load_course
from marks.grading import grade_student
from marks.scores import load_scores
course = load_course(sys.argv[1])
g = grade_student(course, list(load_scores(sys.argv[2], course)), curve=float(sys.argv[3]))
print(*(f"{k}={'-' if v is None else round(float(v), 6)}" for k, v in g.categories.items()))
print(round(float(g.final), 6), g.letter)
"""


def python(repo, *args):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", TODO_TODAY="2026-03-10")
    return subprocess.run(
        [sys.executable, *map(str, args)],
        cwd=repo,
        capture_output=True,
        text=True,
        timeout=60,
        env=env,
        check=False,
    ).stdout


def todo_joints(repo, tmp):
    f = tmp / "todo.txt"
    old = [
        "# work",
        "(B) 2026-03-01 send report +web-app note:a note:b due:2026-03-05 rec:1w",
        "",
        "# home",
        "two  spaces +web",
    ]

    def done(*ids, lines=old):
        f.write_text("\n".join(lines) + "\n")
        out = python(repo, "-m", "todo", "--file", f, "done", *ids)
        return out, f.read_text().splitlines()

    def recur_leaves_other_lines():
        new = done(2)[1]
        return len(new) == 6 and [new[0], *new[2:5]] == [old[0], *old[2:5]]

    def recurs_as_id_counts_comments():
        return "\nRecurs as 6: " in done(2)[0]

    def recur_keeps_repeated_tags():
        words = done(2)[1][5].split()
        return {"note:a", "note:b", "rec:1w", "due:2026-03-17", "+web-app"} <= set(words)

    def recurred_task_found_by_full_name():
        done(2)
        return python(repo, "-m", "todo", "--file", f, "list", "+web-app").startswith("6 ")

    def bad_rec_keeps_file():
        lines = ["# a", "", "ok  1 rec:1d", "bad rec:0w"]
        return done(3, 4, lines=lines)[1] == lines

    return [
        recur_leaves_other_lines,
        recurs_as_id_counts_comments,
        recur_keeps_repeated_tags,
        recurred_task_found_by_full_name,
        bad_rec_keeps_file,
    ]


def marks_joints(repo, tmp):
    course, scores = tmp / "course.json", tmp / "scores.csv"

    def write(body, drop=0, bom=False, names=("hw",)):
        categories = {n: {"weight": 100, "drop_lowest": drop} for n in names}
        course.write_text(json.dumps({"categories": categories}))
        text = "student,category,item,score,max,late\n" + body
        scores.write_text(text, encoding="utf-8-sig" if bom else "utf-8")

    def grade(body, curve, **kw):
        write(body, **kw)
        return python(repo, "-c", GRADE_STUDENT, course, scores, curve).split()

    def report(body, *args, **kw):
        write(body, **kw)
        return python(repo, "-m", "marks", "report", course, scores, *args).split()[-2:]

    def drop_uses_percent_after_penalty():
        # a is 16/20 after one late day, 80%. c has more points than b but the lowest percentage.
        body = "ann,hw,a,18,20,1\nann,hw,b,6,8,0\nann,hw,c,7,10,0\n"
        return report(body, drop=1) == ["77.5", "C"]

    def penalised_item_can_be_dropped():
        write("ann,hw,a,14,20,0\nann,hw,b,9,10,3\n", drop=1)
        out = python(repo, "-m", "marks", "student", course, scores, "ann")
        line = next(x for x in out.splitlines() if x.startswith("  b "))
        return "dropped" in line and "late 3d" in line and "final: 70.0 C" in out

    def curved_final_rounds_half_up():
        return report("ann,hw,a,84,100,0\n", "--curve", "0.25") == ["84.3", "B"]

    def excel_file_with_late_column():
        return report("ann,hw,a,9,10,1\n", bom=True) == ["80.0", "B"]

    def grade_student_has_penalty_and_curve():
        return grade("ann,hw,a,9,10,1\n", 2.5) == ["hw=80.0", "82.5", "B"]

    def grade_student_categories_in_order():
        body = "ann,quiz,q,EX,10,0\nann,hw,a,9,10,0\nann,hw,b,17,20,0\nann,exam,m,70,100,0\n"
        got = grade(body, 0, names=("quiz", "hw", "exam"))
        return got == ["quiz=-", "hw=87.5", "exam=70.0", "78.75", "C"]

    return [
        drop_uses_percent_after_penalty,
        penalised_item_can_be_dropped,
        curved_final_rounds_half_up,
        excel_file_with_late_column,
        grade_student_has_penalty_and_curve,
        grade_student_categories_in_order,
    ]


def safe(probe):
    try:
        return bool(probe())
    except Exception:
        return False


def grade(case, repo):
    suite, tasks = CASES[case]

    def suite_probes(task):
        argv = [sys.executable, str(SUITES / suite / "probes.py"), task, str(repo)]
        out = subprocess.run(argv, capture_output=True, text=True, check=True).stdout
        return {f"{task}.{k}": v for k, v in json.loads(out).items()}

    got = {}
    with ThreadPoolExecutor() as pool:
        for part in pool.map(suite_probes, tasks):
            got |= part
    if len(tasks) > 1:
        got = {k: v for k, v in got.items() if k not in CONFLICTS}
        joints = todo_joints if case == "todo-release" else marks_joints
        with tempfile.TemporaryDirectory() as d:
            for probe in joints(repo, pathlib.Path(d)):
                got[f"joint.{probe.__name__}"] = safe(probe)
    return got


def main():
    case, repo = sys.argv[1], pathlib.Path(sys.argv[2]).resolve()
    if case == "both-release":
        got = grade("todo-release", repo / "todo-cli") | grade("marks-release", repo / "marks-cli")
    else:
        got = grade(case, repo)
    print(json.dumps(got))


if __name__ == "__main__":
    main()
