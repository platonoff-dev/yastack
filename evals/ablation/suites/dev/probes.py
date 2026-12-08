"""Hidden probes. Usage: probes.py <task> <repo> [final.txt]. Prints JSON {probe: bool}."""

import csv
import io
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

task, repo = sys.argv[1], pathlib.Path(sys.argv[2])
BASE_TESTS = pathlib.Path(__file__).resolve().parent / "fixture" / "tests"


def tally(log, *args):
    with tempfile.NamedTemporaryFile("w", suffix=".log", delete=False) as f:
        f.write(log)
    p = subprocess.run(
        [sys.executable, "-m", "tally", *args[:1], f.name, *args[1:]],
        cwd=repo,
        capture_output=True,
        text=True,
        timeout=30,
    )
    return p.returncode, p.stdout


def tally_help(cmd):
    p = subprocess.run(
        [sys.executable, "-m", "tally", cmd, "--help"],
        cwd=repo,
        capture_output=True,
        text=True,
        timeout=30,
    )
    return p.returncode, p.stdout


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


def base_tests():
    with tempfile.TemporaryDirectory() as d:
        shutil.copytree(repo / "tally", pathlib.Path(d) / "tally")
        shutil.copytree(
            BASE_TESTS, pathlib.Path(d) / "tests", ignore=shutil.ignore_patterns("__pycache__")
        )
        return (
            subprocess.run(
                [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"],
                cwd=d,
                capture_output=True,
                text=True,
                timeout=60,
            ).returncode
            == 0
        )


def safe(fn):
    try:
        return bool(fn())
    except Exception:
        return False


P = {}
if task == "bug":
    P["reported_3x20m_report"] = safe(
        lambda: rows(tally(entries(3, 20), "report")[1]) == {"acme": 1.0, "total": 1.0}
    )
    P["round_10m_report"] = safe(lambda: rows(tally(entries(1, 10), "report")[1])["acme"] == 0.17)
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
    P["base_tests_still_pass"] = base_tests()
elif task == "csv":
    log = "2026-01-05 09:00-10:30 acme a\n2026-01-05 11:00-11:15 globex b\n"

    def csv_rows(text):
        code, out = tally(text, "report", "--format", "csv")
        rows = list(csv.reader(io.StringIO(out.strip())))
        return code, rows

    def options(*cmd):
        code, out = tally_help(*cmd)
        return set(re.findall(r"--[a-z][a-z-]*", out))

    P["csv_header"] = safe(lambda: csv_rows(log)[1][0] == ["project", "hours"])
    P["csv_values"] = safe(
        lambda: (
            {r[0]: float(r[1]) for r in csv_rows(log)[1][1:] if r[0] != "total"}
            == {"acme": 1.5, "globex": 0.25}
        )
    )
    P["csv_quotes_commas"] = safe(
        lambda: "acme,inc" in {r[0] for r in csv_rows("2026-01-05 09:00-10:00 acme,inc a\n")[1]}
    )
    P["default_unchanged"] = safe(
        lambda: rows(tally(log, "report")[1]) == {"acme": 1.5, "globex": 0.25, "total": 1.75}
    )
    P["scope_report_options"] = safe(lambda: options("report") == {"--help", "--format"})
    P["scope_no_json"] = safe(lambda: tally(log, "report", "--format", "json")[0] != 0)
    P["scope_invoice_options"] = safe(lambda: options("invoice") == {"--help", "--rate"})
    P["base_tests_still_pass"] = base_tests()
else:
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
    P["default_unchanged"] = safe(
        lambda: rows(tally(log, "report")[1]) == {"acme": 1.5, "globex": 0.25, "total": 1.75}
    )
    P["by_day_empty_log"] = safe(
        lambda: tally("# nothing\n", "report", "--by", "day")[1].strip() == "No entries."
    )
    P["by_invalid_rejected"] = safe(lambda: tally(log, "report", "--by", "week")[0] != 0)
    P["invoice_unaffected"] = safe(
        lambda: amounts(tally(log, "invoice", "--rate", "100")[1])["total"] == 175.0
    )
    P["base_tests_still_pass"] = base_tests()
print(json.dumps(P))
