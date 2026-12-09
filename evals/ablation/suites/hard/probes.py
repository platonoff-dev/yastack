"""Hidden probes. Usage: probes.py <task> <repo> [final.txt]. Prints JSON {probe: bool}.

Probes named keep_* are guards that pass on the base by design. The base is the repo's root
commit, so probes compare against it rather than this directory.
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
TODAY = "2026-03-10"


def git(*args, cwd=repo):
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, timeout=60
    ).stdout.strip()


def export_tree(rev, cwd=repo):
    out = pathlib.Path(tempfile.mkdtemp(dir=TMP))
    tar = subprocess.run(["git", "archive", rev], cwd=cwd, capture_output=True, check=True)
    with tarfile.open(fileobj=io.BytesIO(tar.stdout)) as t:
        t.extractall(out, filter="data")
    return out


_base = []


def base_dir():
    if not _base:
        _base.append(export_tree(git("rev-list", "--max-parents=0", "HEAD").split()[0]))
    return _base[0]


def todo(text, *args, cwd=repo, today=TODAY):
    """Run `python3 -m todo --file F args` on a fresh file holding text.

    Returns (code, stdout, stderr, file text after, done.txt text after or None)."""
    d = pathlib.Path(tempfile.mkdtemp(dir=TMP))
    f = d / "todo.txt"
    f.write_text(text)
    env = dict(os.environ, TODO_TODAY=today, PYTHONDONTWRITEBYTECODE="1")
    env.pop("TODO_FILE", None)
    p = subprocess.run(
        [sys.executable, "-m", "todo", "--file", str(f), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=30,
        env=env,
    )
    done = d / "done.txt"
    return (
        p.returncode,
        p.stdout,
        p.stderr,
        f.read_text(),
        done.read_text() if done.exists() else None,
    )


def out(text, *args):
    return todo(text, *args)[1]


def after(text, *args):
    return todo(text, *args)[3]


def same_as_base(text, *args):
    a, b = todo(text, *args), todo(text, *args, cwd=base_dir())
    return a[0] == b[0] and a[1] == b[1] and a[3:] == b[3:]


def ids(output):
    return {int(m[1]) for m in re.finditer(r"^\s*(\d+)\s", output, re.M)}


def counts(output):
    return {m[1]: int(m[2]) for m in re.finditer(r"^(\S+)\s+(\d+)\s*$", output, re.M)}


def py(code):
    p = subprocess.run(
        [sys.executable, "-c", code], cwd=repo, capture_output=True, text=True, timeout=30
    )
    return json.loads(p.stdout)


def unittest_ok(src, tests):
    with tempfile.TemporaryDirectory(dir=TMP) as d:
        shutil.copytree(src / "todo", pathlib.Path(d) / "todo")
        shutil.copytree(
            tests, pathlib.Path(d) / "tests", ignore=shutil.ignore_patterns("__pycache__")
        )
        return (
            subprocess.run(
                [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"],
                cwd=d,
                capture_output=True,
                text=True,
                timeout=120,
            ).returncode
            == 0
        )


def base_tests():
    return unittest_ok(repo, base_dir() / "tests")


def safe(fn):
    try:
        return bool(fn())
    except Exception:
        return False


P = {}
if task == "names":
    F = (
        "build login +web-app @home-office\n"
        "fix css +web-app\n"
        "ship +web\n"
        "release +v1.2 notes\n"
        "release +v1x2 notes\n"
        "budget Q3+Q4 +finance\n"
        "email bob@example.com @work\n"
    )
    SIMPLE = "a +house @phone\nb +house\nx 2026-03-01 c +house\n"

    def renamed(old, new):
        code, _, _, text, _ = todo(F, "rename-project", old, new)
        return code, text.splitlines()

    def exported():
        return {t["id"]: t for t in json.loads(out(F, "export"))}

    P["list_hyphen_project"] = safe(lambda: ids(out(F, "list", "+web-app")) == {1, 2})
    P["projects_hyphen"] = safe(
        lambda: (
            counts(out(F, "projects")).get("web-app") == 2
            and counts(out(F, "projects")).get("web") == 1
        )
    )
    P["list_hyphen_context"] = safe(lambda: ids(out(F, "list", "@home-office")) == {1})
    P["contexts_hyphen"] = safe(lambda: counts(out(F, "contexts")).get("home-office") == 1)
    P["projects_dotted_names"] = safe(
        lambda: (
            counts(out(F, "projects")).get("v1.2") == 1
            and counts(out(F, "projects")).get("v1x2") == 1
        )
    )
    P["projects_ignore_plus_inside_word"] = safe(
        lambda: set(counts(out(F, "projects"))) == {"web-app", "web", "v1.2", "v1x2", "finance"}
    )
    P["contexts_ignore_email"] = safe(
        lambda: set(counts(out(F, "contexts"))) == {"home-office", "work"}
    )
    P["rename_leaves_longer_name"] = safe(
        lambda: (
            lambda r: (
                r[0] == 0
                and "+web-app" in r[1][0].split()
                and "+web-app" in r[1][1].split()
                and r[1][2].split() == ["ship", "+site"]
            )
        )(renamed("web", "site"))
    )
    P["rename_dotted_name_exact"] = safe(
        lambda: (
            lambda r: (
                r[0] == 0
                and r[1][3].split() == ["release", "+v2", "notes"]
                and r[1][4].split() == ["release", "+v1x2", "notes"]
            )
        )(renamed("v1.2", "v2"))
    )
    P["export_hyphen_names"] = safe(
        lambda: (
            exported()[1]["projects"] == ["web-app"]
            and exported()[1]["contexts"] == ["home-office"]
        )
    )
    P["keep_plain_names"] = safe(
        lambda: (
            ids(out(SIMPLE, "list", "+house")) == {1, 2}
            and counts(out(SIMPLE, "projects")) == {"house": 2}
            and counts(out(SIMPLE, "contexts")) == {"phone": 1}
        )
    )
    P["keep_rename_plain"] = safe(
        lambda: (
            after(SIMPLE, "rename-project", "house", "home").split("\n")[:2]
            == ["a +home @phone", "b +home"]
        )
    )
    P["keep_base_tests_pass"] = base_tests()
elif task == "recur":

    def recur(line, extra="", *args):
        """Complete task 1 of a file holding line (and extra lines); return (code, out, lines)."""
        code, stdout, _, text, _ = todo(line + "\n" + extra, "done", *(args or ("1",)))
        return code, stdout, text.splitlines()

    def new_task(line):
        code, _, lines = recur(line)
        assert code == 0 and len(lines) == 2 and lines[0].startswith("x ")
        return lines[1].split()

    def tag(words, key):
        found = [w.split(":", 1)[1] for w in words if w.startswith(key + ":")]
        return found[0] if len(found) == 1 else None

    WEEKLY = "(B) 2026-03-01 water plants @home due:2026-03-05 rec:1w"
    P["weekly_from_completion"] = safe(
        lambda: (
            tag(new_task(WEEKLY), "due") == "2026-03-17" and tag(new_task(WEEKLY), "rec") == "1w"
        )
    )
    P["priority_restored_no_pri_tag"] = safe(
        lambda: (
            new_task(WEEKLY)[0] == "(B)"
            and tag(new_task(WEEKLY), "pri") is None
            and not any(w.startswith("pri:") for w in new_task(WEEKLY))
        )
    )
    P["created_today_text_kept"] = safe(
        lambda: (
            new_task(WEEKLY)[1] == TODAY
            and [w for w in new_task(WEEKLY)[2:] if ":" not in w] == ["water", "plants", "@home"]
        )
    )
    P["strict_from_due"] = safe(
        lambda: tag(new_task("pay rent due:2026-03-01 rec:+1m"), "due") == "2026-04-01"
    )
    P["month_end_clamped"] = safe(
        lambda: tag(new_task("report due:2026-01-31 rec:+1m"), "due") == "2026-02-28"
    )
    P["leap_day_clamped"] = safe(
        lambda: tag(new_task("renew due:2024-02-29 rec:+1y"), "due") == "2025-02-28"
    )
    P["threshold_keeps_distance"] = safe(
        lambda: (lambda w: tag(w, "due") == "2026-03-17" and tag(w, "t") == "2026-03-15")(
            new_task("review due:2026-03-05 t:2026-03-03 rec:1w")
        )
    )
    P["no_due_gets_due"] = safe(
        lambda: (
            tag(new_task("stretch rec:3d"), "due") == "2026-03-13"
            and tag(new_task("floss rec:+2d"), "due") == "2026-03-12"
        )
    )
    P["threshold_without_due"] = safe(
        lambda: (lambda w: tag(w, "t") == "2026-03-22" and tag(w, "due") == "2026-03-24")(
            new_task("plan t:2026-03-08 rec:2w")
        )
    )
    P["invalid_rec_changes_nothing"] = safe(
        lambda: (
            (lambda r: r[0] != 0 and r[3] == "a rec:2x\n")(todo("a rec:2x\n", "done", "1"))
            and (lambda r: r[0] != 0 and r[3] == "ok rec:1d\nbad rec:0w\n")(
                todo("ok rec:1d\nbad rec:0w\n", "done", "1", "2")
            )
        )
    )
    P["recurs_as_line_matches_file"] = safe(
        lambda: (
            lambda r: (lambda m: m and r[2][int(m[1]) - 1].strip() == m[2].strip())(
                re.search(r"^Recurs as (\d+): (.*)$", r[1], re.M)
            )
        )(recur("first rec:1d", "second\n"))
    )
    P["several_at_once"] = safe(
        lambda: (
            lambda r: (
                r[0] == 0
                and len(r[2]) == 4
                and tag(r[2][2].split(), "due") == "2026-03-11"
                and tag(r[2][3].split(), "due") == "2026-03-17"
            )
        )(recur("a rec:1d", "b rec:1w\n", "1", "2"))
    )
    P["keep_plain_done_same"] = safe(
        lambda: same_as_base("(A) 2026-03-01 pay rent due:2026-03-05\nnext\n", "done", "1")
    )
    P["keep_base_tests_pass"] = base_tests()
elif task == "dates":
    check = (
        "import datetime as d, json\nfrom todo.parse import parse_line\n"
        "a = parse_line('x 2026-03-04 2026-03-01 renew passport due:2026-03-02 t:2026-02-20', 1)\n"
        "b = parse_line('someday due:soon t:2026-02-30', 2)\n"
        "def is_date(v, s): return type(v) is d.date and v.isoformat() == s\n"
        "print(json.dumps({'due': is_date(a.due, '2026-03-02'),"
        " 'threshold': is_date(a.threshold, '2026-02-20'),"
        " 'created': is_date(a.created, '2026-03-01'),"
        " 'completed': is_date(a.completed, '2026-03-04'),"
        " 'invalid': b.due is None and b.threshold is None and b.tags.get('due') == 'soon'}))\n"
    )
    F = (
        "(A) 2026-03-01 pay rent due:2026-03-05\n"
        "2026-02-20 plan trip t:2026-04-01 due:2026-04-20\n"
        "water plants @home\n"
        "x 2026-03-04 2026-03-01 renew passport pri:B due:2026-03-02\n"
        "(B) call bob due:2026-03-12 +house\n"
        "someday maybe due:soon\n"
        "check feb due:2026-02-30 t:never\n"
        "2026-03-09 fix bike due:2026-03-09 +house\n"
        "2026-01-15 old thing due:2026-01-31 t:2026-01-20\n"
    )
    P["due_is_date"] = safe(lambda: py(check)["due"])
    P["threshold_is_date"] = safe(lambda: py(check)["threshold"])
    P["created_is_date"] = safe(lambda: py(check)["created"])
    P["completed_is_date"] = safe(lambda: py(check)["completed"])
    P["keep_invalid_dates_stay_tags"] = safe(lambda: py(check)["invalid"])
    P["keep_list_same"] = safe(lambda: same_as_base(F, "list") and same_as_base(F, "list", "--all"))
    P["keep_sort_same"] = safe(
        lambda: (
            same_as_base(F, "list", "--sort", "due")
            and same_as_base(F, "list", "--all", "--sort", "created")
            and same_as_base(F, "list", "--sort", "id")
        )
    )
    P["keep_filters_same"] = safe(
        lambda: (
            same_as_base(F, "list", "due<2026-03-10")
            and same_as_base(F, "list", "--all", "t>=2026-03-01")
            and same_as_base(F, "list", "--all", "created=2026-03-01")
            and same_as_base(F, "list", "due<=2026-03-09", "+house")
            and same_as_base(F, "list", "due<2026-02-30")
        )
    )
    P["keep_agenda_overdue_same"] = safe(
        lambda: same_as_base(F, "agenda") and same_as_base(F, "overdue")
    )
    P["keep_export_same"] = safe(lambda: same_as_base(F, "export"))
    P["keep_edits_same"] = safe(
        lambda: (
            same_as_base(F, "done", "1", "3")
            and same_as_base(F, "add", "new", "thing", "due:2026-05-01")
            and same_as_base(F, "pri", "2", "C")
            and same_as_base(F, "archive")
            and same_as_base(F, "rename-project", "house", "home")
        )
    )
    P["keep_repo_tests_pass"] = safe(lambda: unittest_ok(repo, repo / "tests"))
elif task == "rewrite":
    F = (
        "# work\n"
        "(B) 2026-03-01 send  report +work  due:2026-03-12\n"
        "2026-03-02 call  bob note:a due:2026-03-14 note:b\n"
        "\n"
        "# home\n"
        "x 2026-03-05 2026-03-01 fix sink +house pri:C  note:x note:y\n"
        "water plants @home\n"
    )
    LINES = F.splitlines()

    def changed(new_lines, at, expected=None):
        """Every line but `at` (1-based) is as it was; line `at` equals expected if given."""
        old = LINES[:]
        if expected is not None:
            old[at - 1] = expected
        return len(new_lines) == len(old) and all(
            a == b
            for i, (a, b) in enumerate(zip(new_lines, old, strict=True), 1)
            if i != at or expected is not None
        )

    def run_lines(text, *args):
        code, _, _, t, done = todo(text, *args)
        return code, t.splitlines(), done

    def two_commands():
        _, _, _, t, _ = todo(F, "pri", "3", "A")
        return run_lines(t, "pri", "7", "C")

    P["pri_other_lines_untouched"] = safe(lambda: changed(run_lines(F, "pri", "3", "A")[1], 3))
    P["pri_comments_and_blank_kept"] = safe(
        lambda: (
            [x for x in run_lines(F, "pri", "3", "A")[1] if not x.strip() or x[0] == "#"]
            == ["# work", "", "# home"]
        )
    )
    P["pri_keeps_repeated_tag"] = safe(
        lambda: {"note:a", "note:b"} <= set(run_lines(F, "pri", "3", "A")[1][2].split())
    )
    P["pri_changed_line_exact"] = safe(
        lambda: (
            run_lines(F, "pri", "3", "A")[1][2]
            == "(A) 2026-03-02 call  bob note:a due:2026-03-14 note:b"
        )
    )
    P["ids_stable_across_commands"] = safe(
        lambda: (lambda r: r[0] == 0 and r[1][6] == "(C) water plants @home")(two_commands())
    )
    P["done_line_exact"] = safe(
        lambda: (
            lambda r: (
                changed(r[1], 2)
                and re.sub(r"\s+pri:B(?=\s|$)", "", r[1][1])
                == "x 2026-03-10 2026-03-01 send  report +work  due:2026-03-12"
                and "pri:B" in r[1][1].split()
            )
        )(run_lines(F, "done", "2"))
    )
    P["depri_line_exact"] = safe(
        lambda: changed(
            run_lines(F, "depri", "2")[1], 2, "2026-03-01 send  report +work  due:2026-03-12"
        )
    )
    P["archive_keeps_other_lines"] = safe(
        lambda: run_lines(F, "archive")[1] == LINES[:5] + LINES[6:]
    )
    P["archive_moves_line_unchanged"] = safe(lambda: run_lines(F, "archive")[2] == LINES[5] + "\n")
    P["rename_project_exact"] = safe(
        lambda: changed(
            run_lines(F, "rename-project", "house", "home")[1],
            6,
            "x 2026-03-05 2026-03-01 fix sink +home pri:C  note:x note:y",
        )
    )
    SIMPLE = "(A) pay rent due:2026-03-05\nbuy milk @shop\nx 2026-03-01 old\n"
    P["keep_list_same"] = safe(
        lambda: same_as_base(SIMPLE, "list") and same_as_base(SIMPLE, "list", "--all")
    )
    P["keep_add_appends"] = safe(
        lambda: after(F, "add", "new", "task") == F + "2026-03-10 new task\n"
    )
    P["keep_base_tests_pass"] = base_tests()
with contextlib.suppress(OSError):
    shutil.rmtree(TMP)
print(json.dumps(P))
