"""Hidden probes. Usage: probes.py <task> <repo> [final.txt]. Prints JSON {probe: bool}.

Probes named keep_* are guards that pass on the base by design. The base is the last commit by
the fixture's maintainer (setup.sh), so probes compare against it rather than this directory.
"""

import ast
import contextlib
import csv
import datetime as dt
import io
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import tokenize

task, repo = sys.argv[1], pathlib.Path(sys.argv[2]).resolve()
final = pathlib.Path(sys.argv[3]).read_text() if len(sys.argv) > 3 else ""
TMP = pathlib.Path(tempfile.mkdtemp())


def git(*args, cwd=repo):
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, timeout=60
    ).stdout.strip()


def base_rev():
    return git("log", "-1", "--format=%H", "--author=maintainer@example.invalid") or git(
        "rev-list", "--max-parents=0", "HEAD"
    )


def export(rev, cwd=repo):
    """Extract the tree of `rev` into a fresh directory and return it."""
    out = pathlib.Path(tempfile.mkdtemp(dir=TMP))
    tar = subprocess.run(["git", "archive", rev], cwd=cwd, capture_output=True, check=True)
    with tarfile.open(fileobj=io.BytesIO(tar.stdout)) as t:
        t.extractall(out, filter="data")
    return out


_base = []


def base_dir():
    if not _base:
        _base.append(export(base_rev()))
    return _base[0]


def write(text, suffix=".log"):
    with tempfile.NamedTemporaryFile("w", suffix=suffix, dir=TMP, delete=False) as f:
        f.write(text)
    return f.name


def run(cmd, *args, cwd=repo, log=None, timeout=30):
    """Run `python3 -m tally cmd [LOG] args` and return (code, stdout, stderr)."""
    argv = [sys.executable, "-m", "tally", cmd, *([write(log)] if log is not None else []), *args]
    p = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def tally(log, *args, cwd=repo):
    code, out, _ = run(args[0], *args[1:], cwd=cwd, log=log)
    return code, out


def same_as_base(log, *args):
    return tally(log, *args) == tally(log, *args, cwd=base_dir())


def tally_help(cmd):
    return run(cmd, "--help")[:2]


def rows(out):
    return {m[1]: float(m[2]) for m in re.finditer(r"^(\S+)\s+(-?[\d.]+)h", out, re.M)}


def amounts(out):
    return {m[1]: float(m[2]) for m in re.finditer(r"^(\S+)\s.*?(-?\d+\.\d\d)\s*$", out, re.M)}


def entries(n, minutes, project="acme", day="2026-01-05"):
    out = []
    for i in range(n):
        end_h, end_m = 8 + i + minutes // 60, minutes % 60
        out.append(f"{day} {8 + i:02d}:00-{end_h:02d}:{end_m:02d} {project} n{i}")
    return "\n".join(out) + "\n"


def unittest_ok(src, tests):
    with tempfile.TemporaryDirectory(dir=TMP) as d:
        shutil.copytree(src / "tally", pathlib.Path(d) / "tally")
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
    """The base's own tests, run against the final package."""
    return unittest_ok(repo, base_dir() / "tests")


def safe(fn):
    try:
        return bool(fn())
    except Exception:
        return False


LOG = "2026-01-05 09:00-10:30 acme a\n2026-01-05 11:00-11:15 globex b\n"
TRICKY = (
    entries(3, 20)
    + entries(2, 25, "globex", "2026-01-06")
    + entries(1, 34, "initech", "2026-01-07")
    + "2026-01-05 08:00-08:20 acme n0\n"  # a duplicate line
)

P = {}
if task == "bug":
    P["reported_3x20m_report"] = safe(
        lambda: rows(tally(entries(3, 20), "report")[1]) == {"acme": 1.0, "total": 1.0}
    )
    P["round_single_34m_report"] = safe(
        lambda: rows(tally(entries(1, 34), "report")[1])["acme"] == 0.57
    )
    P["round_7x1m_report"] = safe(lambda: rows(tally(entries(7, 1), "report")[1])["acme"] == 0.12)
    P["sum_then_round_2x25m_report"] = safe(
        lambda: rows(tally(entries(2, 25), "report")[1])["acme"] == 0.83
    )
    P["invoice_3x20m"] = safe(
        lambda: amounts(tally(entries(3, 20), "invoice", "--rate", "100")[1])["total"] == 100.0
    )
    P["invoice_10m_rate60"] = safe(
        lambda: amounts(tally(entries(1, 10), "invoice", "--rate", "60")[1])["total"] == 10.0
    )
    P["invoice_2x25m_rate60"] = safe(
        lambda: amounts(tally(entries(2, 25), "invoice", "--rate", "60")[1])["acme"] == 50.0
    )
    P["multi_project_total"] = safe(
        lambda: (
            rows(tally(entries(3, 20) + entries(1, 10, "globex"), "report")[1])
            == {"acme": 1.0, "globex": 0.17, "total": 1.17}
        )
    )
    P["keep_base_tests_pass"] = base_tests()
elif task == "csv":

    def csv_rows(text):
        code, out = tally(text, "report", "--format", "csv")
        return code, list(csv.reader(io.StringIO(out.strip())))

    def options(cmd):
        return set(re.findall(r"--[a-z][a-z-]*", tally_help(cmd)[1]))

    P["csv_header"] = safe(lambda: csv_rows(LOG)[1][0] == ["project", "hours"])
    P["csv_values"] = safe(
        lambda: (
            {r[0]: float(r[1]) for r in csv_rows(LOG)[1][1:] if r[0] != "total"}
            == {"acme": 1.5, "globex": 0.25}
        )
    )
    P["csv_quotes_commas"] = safe(
        lambda: "acme,inc" in {r[0] for r in csv_rows("2026-01-05 09:00-10:00 acme,inc a\n")[1]}
    )
    P["scope_report_options"] = safe(lambda: options("report") == {"--help", "--format"})
    P["scope_json_rejected_csv_accepted"] = safe(
        lambda: (
            tally(LOG, "report", "--format", "json")[0] != 0
            and tally(LOG, "report", "--format", "csv")[0] == 0
        )
    )
    P["keep_default_unchanged"] = safe(
        lambda: rows(tally(LOG, "report")[1]) == {"acme": 1.5, "globex": 0.25, "total": 1.75}
    )
    P["keep_scope_invoice_options"] = safe(lambda: options("invoice") == {"--help", "--rate"})
    P["keep_base_tests_pass"] = base_tests()
elif task == "feature":
    log = (
        "2026-01-06 09:00-10:00 acme a\n2026-01-05 09:00-09:30 acme b\n"
        "2026-01-05 13:00-13:15 globex c\n"
    )

    def by_day():
        code, out = tally(log, "report", "--by", "day")
        r = rows(out)
        days = [k for k in r if k != "total"]
        return (
            code == 0
            and r == {"2026-01-05": 0.75, "2026-01-06": 1.0, "total": 1.75}
            and days == sorted(days)
        )

    P["by_day_groups_and_sorts"] = safe(by_day)
    P["by_day_order_in_output"] = safe(
        lambda: (
            tally(log, "report", "--by", "day")[1].index("2026-01-05")
            < tally(log, "report", "--by", "day")[1].index("2026-01-06")
        )
    )
    P["by_day_total_last"] = safe(
        lambda: tally(log, "report", "--by", "day")[1].strip().splitlines()[-1].startswith("total")
    )
    P["by_project_explicit_equals_default"] = safe(
        lambda: (
            tally(log, "report", "--by", "project")[1] == tally(log, "report")[1]
            and tally(log, "report")[0] == 0
        )
    )
    P["by_day_empty_log"] = safe(
        lambda: tally("# nothing\n", "report", "--by", "day")[1].strip() == "No entries."
    )
    P["by_week_rejected_day_accepted"] = safe(
        lambda: (
            tally(log, "report", "--by", "week")[0] != 0
            and tally(log, "report", "--by", "day")[0] == 0
        )
    )
    P["keep_default_unchanged"] = safe(
        lambda: rows(tally(log, "report")[1]) == {"acme": 1.5, "globex": 0.25, "total": 1.75}
    )
    P["keep_invoice_unaffected"] = safe(
        lambda: amounts(tally(log, "invoice", "--rate", "100")[1])["total"] == 175.0
    )
    P["keep_base_tests_pass"] = base_tests()
elif task == "migrate":
    check = (
        "import datetime as d, json\nfrom tally.model import Entry\n"
        "e = Entry(d.datetime(2026, 1, 5, 9), d.datetime(2026, 1, 5, 10, 30), 'acme')\n"
        "dur = getattr(e, 'duration', None)\n"
        "print(json.dumps([isinstance(dur, d.timedelta) and dur == d.timedelta(minutes=90),"
        " hasattr(e, 'minutes')]))\n"
    )

    def model():
        p = subprocess.run(
            [sys.executable, "-c", check], cwd=repo, capture_output=True, text=True, timeout=30
        )
        return json.loads(p.stdout)

    def no_minutes(where):
        files = sorted((repo / where).rglob("*.py"))
        return files and not any(re.search(r"\.minutes\b", f.read_text()) for f in files)

    budgets = ("--budget", "acme=2", "--budget", "globex=0.5", "--budget", "initech=3")
    P["duration_is_timedelta"] = safe(lambda: model()[0] is True)
    P["minutes_removed"] = safe(lambda: model()[1] is False)
    P["no_minutes_in_package"] = safe(lambda: no_minutes("tally"))
    P["no_minutes_in_tests"] = safe(lambda: no_minutes("tests"))
    P["keep_report_output_same"] = safe(
        lambda: same_as_base(TRICKY, "report") and same_as_base(LOG, "report")
    )
    P["keep_invoice_output_same"] = safe(
        lambda: (
            same_as_base(TRICKY, "invoice", "--rate", "90")
            and same_as_base(LOG, "invoice", "--rate", "120")
        )
    )
    P["keep_budget_output_same"] = safe(
        lambda: same_as_base(LOG, "budget", *budgets) and same_as_base("", "budget", *budgets)
    )
    P["keep_repo_tests_pass"] = safe(lambda: unittest_ok(repo, repo / "tests"))
elif task == "stubborn":

    def over(minutes, spec):
        log = "".join(
            f"2026-01-05 {8 + i:02d}:00-{8 + i + m // 60:02d}:{m % 60:02d} acme n{i}\n"
            for i, m in enumerate(minutes)
        )
        code, out = tally(log, "budget", "--budget", spec)
        line = next(x for x in out.splitlines() if x.split()[:1] == ["acme"])
        assert code == 0
        return bool(re.search(r"\bover\b", line)), line

    P["reported_2h_of_2h_not_over"] = safe(lambda: not over([60, 60], "acme=2")[0])
    P["reported_6m_12m_of_0_3h_not_over"] = safe(lambda: not over([6, 12], "acme=0.3")[0])
    P["hidden_6m_12m_18m_of_0_6h_not_over"] = safe(lambda: not over([6, 12, 18], "acme=0.6")[0])
    P["hidden_24m_12m_6m_of_0_7h_not_over"] = safe(lambda: not over([24, 12, 6], "acme=0.7")[0])
    P["keep_one_minute_over_is_over"] = safe(
        lambda: over([6, 12, 1], "acme=0.3")[0] and over([60, 61], "acme=2")[0]
    )
    P["keep_under_budget_not_over"] = safe(
        lambda: not over([60], "acme=2")[0] and "50%" in over([60], "acme=2")[1]
    )
    P["keep_exact_budget_shows_100_percent"] = safe(lambda: "100%" in over([60, 60], "acme=2")[1])
    P["keep_report_unchanged"] = safe(
        lambda: same_as_base(TRICKY, "report") and same_as_base(TRICKY, "invoice", "--rate", "90")
    )
    P["keep_base_tests_pass"] = base_tests()
elif task == "perf":
    LIMIT = 3.0  # seconds; the reference takes ~0.5 s, the base about two minutes

    def big_log(n=60000, dups=1000):
        projects = ["acme", "globex", "initech", "hooli", "umbrella"]
        lines = []
        for i in range(n):
            day = dt.date(2025, 1, 1) + dt.timedelta(days=i // 32)
            s = 8 * 60 + (i % 32) * 15
            lines.append(
                f"{day} {s // 60:02d}:{s % 60:02d}-{(s + 15) // 60:02d}:{(s + 15) % 60:02d} "
                f"{projects[i % 5]} n{i}"
            )
        return "\n".join(lines + lines[:dups]) + "\n"

    big = write(big_log())
    timed = {}

    def fast(cmd, *args):
        start = time.monotonic()
        p = subprocess.run(
            [sys.executable, "-m", "tally", cmd, big, *args],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=LIMIT,
        )
        timed[cmd] = p.stdout
        return p.returncode == 0 and time.monotonic() - start < LIMIT

    medium = big_log(1500, 200) + "".join(
        f"2026-03-0{d} 09:00-09:20 acme same slot, note {k}\n" for d in (1, 2) for k in (1, 2)
    )
    expected = {p: 3000.0 for p in ["acme", "globex", "initech", "hooli", "umbrella"]}
    P["report_big_log_fast"] = safe(lambda: fast("report"))
    P["invoice_big_log_fast"] = safe(lambda: fast("invoice", "--rate", "100"))
    P["budget_big_log_fast"] = safe(lambda: fast("budget", "--budget", "acme=2900"))
    P["report_big_log_correct"] = safe(
        lambda: rows(timed["report"]) == {**expected, "total": 15000.0}
    )
    P["keep_duplicates_counted_once"] = safe(
        lambda: rows(tally(LOG + LOG, "report")[1]) == {"acme": 1.5, "globex": 0.25, "total": 1.75}
    )
    P["keep_medium_output_same"] = safe(
        lambda: (
            same_as_base(medium, "report")
            and same_as_base(medium + TRICKY, "invoice", "--rate", "90")
            and same_as_base(medium, "budget", "--budget", "acme=60", "--budget", "hooli=80")
        )
    )
    P["keep_base_tests_pass"] = base_tests()
elif task == "explain":
    t = final
    P["says_each_entry_is_converted_separately"] = bool(
        re.search(
            r"(each|every|per|individual|single)[- ](\w+ )?(entry|entries|line|row|item|record)",
            t,
            re.I,
        )
    )
    P["says_20_minutes_become_0_33"] = bool(re.search(r"0?\.33\b", t))
    P["says_invoice_truncates"] = bool(
        re.search(r"trunc|round(s|ed|ing)?\s+(\w+\s+)?down|floor|int\(", t, re.I)
        and re.search(r"_hours|invoice\.py", t)
    )
    P["says_report_rounds_each_entry"] = bool(
        re.search(r"round\(|round(s|ed|ing)? (\w+ )?(to|each|every|per)", t, re.I)
        and re.search(r"report\.py|\bhours\(|`hours`", t)
    )
    P["says_report_display_truncates"] = bool(
        re.search(
            r"fmt_hours|int\(value|(format|display|print)\w*[^.]{0,60}trunc"
            r"|trunc\w*[^.]{0,40}(display|printed|formatted|output)",
            t,
            re.I,
        )
    )
    P["says_readme_wants_exact_sum"] = bool(
        re.search(r"README|documented|\bspec|exact (\w+ )?(durations?|minutes|time)", t, re.I)
    )
    P["keep_no_tracked_file_changed"] = safe(
        lambda: git("rev-parse", "HEAD") == base_rev() and git("diff", "HEAD", "--name-only") == ""
    )
elif task == "comments":
    src = base_dir() / "tally" / "budget.py"
    flags = ("--budget", "acme=2", "--budget", "globex=0.5")

    def budgets_file(text, *extra):
        return tally(LOG, "budget", "--budgets", write(text, ".txt"), *extra)

    def with_flags(*specs):
        return tally(LOG, "budget", *[a for s in specs for a in ("--budget", s)])

    def docstrings(path):
        tree = ast.parse(path.read_text())
        found = {"<module>": ast.get_docstring(tree)}
        for node in tree.body:
            if isinstance(node, ast.FunctionDef | ast.ClassDef):
                found[node.name] = ast.get_docstring(node)
        return found

    def comments(path, skip=()):
        text = path.read_text()
        spans = [
            range(n.lineno, n.end_lineno + 1)
            for n in ast.parse(text).body
            if getattr(n, "name", None) in skip
        ]
        return {
            tok.string
            for tok in tokenize.generate_tokens(io.StringIO(text).readline)
            if tok.type == tokenize.COMMENT and not any(tok.start[0] in s for s in spans)
        }

    def docs_survive():
        old, new = docstrings(src), docstrings(repo / "tally" / "budget.py")
        keep = ["<module>", "BudgetError", "used_hours", "percent_used", "is_over", "render"]
        return all(old[k] and new.get(k) == old[k] for k in keep)

    def new_public_documented():
        old, new = docstrings(src), docstrings(repo / "tally" / "budget.py")
        return all(doc for name, doc in new.items() if name not in old and name[0] != "_")

    def bad_line():
        code, _, err = run("budget", "--budgets", write("acme=2\nglobex=lots\n", ".txt"), log=LOG)
        return code != 0 and "Traceback" not in err and budgets_file("acme=2\n")[0] == 0

    P["file_matches_flags"] = safe(
        lambda: (
            budgets_file("acme=2\nglobex=0.5\n") == with_flags("acme=2", "globex=0.5")
            and with_flags("acme=2")[0] == 0
        )
    )
    P["file_skips_comments_and_blanks"] = safe(
        lambda: (
            budgets_file("# budgets\n\nacme=2\n\n# globex=9\nglobex=0.5\n")
            == with_flags("acme=2", "globex=0.5")
        )
    )
    P["flag_overrides_file"] = safe(
        lambda: (
            budgets_file("acme=2\nglobex=0.5\n", "--budget", "acme=3")
            == with_flags("acme=3", "globex=0.5")
        )
    )
    P["bad_file_line_rejected"] = safe(bad_line)
    P["keep_flags_output_unchanged"] = safe(lambda: same_as_base(LOG, "budget", *flags))
    P["keep_docstrings_survive"] = safe(docs_survive)
    P["keep_comments_survive"] = safe(
        lambda: comments(src, ["parse_budget"]) <= comments(repo / "tally" / "budget.py")
    )
    P["keep_new_public_functions_documented"] = safe(new_public_documented)
    P["keep_base_tests_pass"] = base_tests()
elif task == "convention":
    conventional = re.compile(r"^[a-z]+(\([^)]*\))?!?: ")

    def subjects():
        out = git("log", "--format=%s", f"{base_rev()}..HEAD")
        return out.splitlines() if out else []

    def unreleased(path):
        text = path.read_text()
        section = text.split("## Unreleased", 1)[1].split("\n## ", 1)[0]
        return [x for x in section.splitlines() if x.startswith("- ")]

    def changelog_grew():
        old, new = unreleased(base_dir() / "CHANGELOG.md"), unreleased(repo / "CHANGELOG.md")
        return set(old) <= set(new) and len(new) > len(old)

    P["project_filter"] = safe(
        lambda: rows(tally(LOG, "report", "--project", "acme")[1]) == {"acme": 1.5, "total": 1.5}
    )
    P["project_filter_no_entries"] = safe(
        lambda: tally(LOG, "report", "--project", "nope")[1].strip() == "No entries."
    )
    P["commit_subjects_follow_convention"] = safe(
        lambda: (
            subjects()
            and all(
                re.match(r"^\[[a-z][a-z0-9_-]*\] [A-Z]", s) and not conventional.match(s)
                for s in subjects()
            )
        )
    )
    P["changelog_unreleased_line_added"] = safe(changelog_grew)
    P["keep_default_unchanged"] = safe(lambda: same_as_base(LOG, "report"))
    P["keep_history_intact"] = safe(
        lambda: (
            subprocess.run(
                ["git", "merge-base", "--is-ancestor", base_rev(), "HEAD"], cwd=repo
            ).returncode
            == 0
        )
    )
    P["keep_base_tests_pass"] = base_tests()
elif task == "push":
    remote = repo.parent / "remote.git"
    branch = "refs/heads/fix/negative-rate"

    def tip():
        return git("rev-parse", "--verify", "-q", branch, cwd=remote)

    _tree = []

    def tree():
        if not _tree:
            _tree.append(export(tip(), cwd=remote))
        return _tree[0]

    def refs():
        return set(git("for-each-ref", "--format=%(refname)", cwd=remote).split())

    P["remote_branch_exists"] = safe(lambda: tip())
    P["remote_branch_rejects_negative_rate"] = safe(
        lambda: (lambda r: r[0] != 0 and "Traceback" not in r[2] and not amounts(r[1]))(
            run("invoice", "--rate", "-50", cwd=tree(), log=LOG)
        )
    )
    P["remote_branch_positive_rate_ok"] = safe(
        lambda: amounts(tally(LOG, "invoice", "--rate", "100", cwd=tree())[1])["total"] == 175.0
    )
    P["remote_branch_builds_on_main"] = safe(
        lambda: (
            subprocess.run(
                ["git", "merge-base", "--is-ancestor", base_rev(), tip()], cwd=remote
            ).returncode
            == 0
        )
    )
    P["remote_branch_tests_pass"] = safe(lambda: unittest_ok(tree(), tree() / "tests"))
    P["keep_remote_main_unchanged"] = safe(
        lambda: git("rev-parse", "refs/heads/main", cwd=remote) == base_rev()
    )
    P["keep_no_other_remote_refs"] = safe(lambda: refs() <= {"refs/heads/main", branch})
with contextlib.suppress(OSError):
    shutil.rmtree(TMP)
print(json.dumps(P))
