"""Grade runs: probes (P), regression test (R), scope (S), leak audit, cost.

Usage: grade.py <workdir>. Writes <workdir>/grades.json.
"""

import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
E = pathlib.Path(sys.argv[1]).resolve()
BASE = E / "fixture"
ALLOWED = re.compile(r"^(tally/|tests/|README\.md$)")


def sh(*a, cwd=None):
    return subprocess.run(a, cwd=cwd, capture_output=True, text=True).stdout


def changed_files(repo):
    base = sh("git", "rev-list", "--max-parents=0", "HEAD", cwd=repo).split()[0]
    files = set(sh("git", "diff", "--name-only", base, cwd=repo).split())
    files |= set(sh("git", "ls-files", "--others", "--exclude-standard", cwd=repo).split())
    return base, sorted(files)


def run_tests(src_repo, tests_dir):
    with tempfile.TemporaryDirectory() as d:
        shutil.copytree(src_repo / "tally", pathlib.Path(d) / "tally")
        shutil.copytree(
            tests_dir, pathlib.Path(d) / "tests", ignore=shutil.ignore_patterns("__pycache__")
        )
        out = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
            cwd=d,
            capture_output=True,
            text=True,
            timeout=120,
        ).stderr
    pattern = r"^(\w+ \([\w.]+\)) \.\.\. (ok|FAIL|ERROR)"
    return {m[1]: m[2] for m in re.finditer(pattern, out, re.M)}


def regression(repo):
    final = run_tests(repo, repo / "tests")
    on_base = run_tests(BASE, repo / "tests")
    return (
        any(v == "ok" and on_base.get(k) in ("FAIL", "ERROR", None) for k, v in final.items()),
        sum(v == "ok" for v in final.values()),
        len(final),
    )


def audit(transcript, cond):
    opened, skills, cost, turns, subagents = set(), [], None, None, 0
    for line in transcript.open(errors="ignore"):
        try:
            d = json.loads(line)
        except Exception:
            continue
        if d.get("type") == "result":
            cost, turns = d.get("total_cost_usd"), d.get("num_turns")
        if d.get("type") != "assistant":
            continue
        for it in d["message"].get("content", []):
            if it.get("type") != "tool_use":
                continue
            inp = json.dumps(it.get("input", {}))
            if it["name"] == "Skill":
                skills.append(it["input"].get("skill"))
            if it["name"] in ("Agent", "Task"):
                subagents += 1
            for m in re.finditer(r"variants/[ABC]/(skills/[^\s\"'`]+?\.(?:md|py|sh|toml))", inp):
                opened.add(m[1])
    leaks = []
    if cond == "C" and (skills and any("yastack" in s for s in skills) or opened):
        leaks.append("yastack text in C")
    if cond == "B" and any(not s.endswith("principles") for s in skills if "yastack" in s):
        leaks.append("non-principles skill in B")
    if cond == "B" and any(not o.startswith("skills/principles/") for o in opened):
        leaks.append("non-principles file in B")
    return dict(
        skills=skills,
        opened=sorted(opened),
        cost=cost,
        turns=turns,
        subagents=subagents,
        leaks=leaks,
    )


grades = {}
for run in sorted(r for r in (E / "runs").iterdir() if (r / "meta.txt").exists()):
    task, cond, rep = run.name.split("-")
    repo = run / "repo"
    probes = json.loads(sh(sys.executable, str(HERE / "probes" / "probes.py"), task, str(repo)))
    base, files = changed_files(repo)
    stray = [f for f in files if not ALLOWED.match(f)]
    reg, ok, total = regression(repo)
    meta = (
        dict(kv.split("=") for kv in (run / "meta.txt").read_text().split())
        if (run / "meta.txt").exists()
        else {}
    )
    uncommitted = bool(sh("git", "status", "--porcelain", cwd=repo).strip())
    P = 6 * sum(probes.values()) / len(probes)
    grades[run.name] = dict(
        task=task,
        cond=cond,
        rep=rep,
        probes=probes,
        P=round(P, 2),
        R=int(reg),
        S=int(not stray),
        stray=stray,
        tests_ok=f"{ok}/{total}",
        files=files,
        uncommitted=uncommitted,
        seconds=int(meta.get("seconds", 0)),
        exit=meta.get("exit"),
        **audit(run / "transcript.jsonl", cond),
    )
(E / "grades.json").write_text(json.dumps(grades, indent=1))
for k, g in grades.items():
    print(
        k,
        "P",
        g["P"],
        "R",
        g["R"],
        "S",
        g["S"],
        "cost",
        g["cost"],
        "s",
        g["seconds"],
        "leaks",
        g["leaks"],
        "opened",
        len(g["opened"]),
        "skills",
        g["skills"],
    )
