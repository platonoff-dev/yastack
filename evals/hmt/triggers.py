#!/usr/bin/env python3
"""Check that hmt and ship load when the user names them, and only then.

Usage: triggers.py <workdir> [--stack DIR] [--harness claude,codex,agy] [--reps N] [--jobs N]

Each prompt in triggers.json runs once per rep in a fresh session with only this stack installed.
The skill that loads is read from the transcript. A finished run is kept.
"""

import argparse
import concurrent.futures as cf
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "ship")]
import harness as H  # noqa: E402
from run import isolated  # noqa: E402

FIXTURE = HERE.parent / "ablation/suites/dev/fixture"
PROMPTS = json.loads((HERE / "triggers.json").read_text())
ENTRY_POINTS = {"hmt", "ship"}
TIMEOUT = 420


def loaded(cli, run, prompt):
    """Entry points the session loaded. A typed command loads its skill without a tool call."""
    skills = set(H.digest(cli, run)["skills"]) & ENTRY_POINTS
    typed = prompt.split()[0].lstrip("/$").split(":")[-1]
    if prompt[0] in "/$" and typed in ENTRY_POINTS:
        skills.add(typed)
    return sorted(skills)


def one(job):
    cli, n, rep, work, stack, home = job
    spec, run = PROMPTS[n], work / f"{cli}-{job[1]}-{job[2]}"
    if not (run / "done").exists():
        shutil.rmtree(run, ignore_errors=True)
        shutil.copytree(FIXTURE, run / "repo")
        subprocess.run(["git", "init", "-q"], cwd=run / "repo", check=True)
        argv, extra = H.command(cli, stack, home, run, run / "repo", spec["prompt"], 5)
        env = {k: os.environ[k] for k in ("HOME", "PATH", "USER") if k in os.environ}
        env |= {"LANG": "C.UTF-8", "TERM": "dumb"} | extra
        if cli == "claude":
            env = isolated(run / "home")
        with (run / "transcript.jsonl").open("w") as out, (run / "stderr.txt").open("w") as err:
            try:
                code = subprocess.run(
                    argv,
                    cwd=run / "repo",
                    stdin=subprocess.DEVNULL,
                    stdout=out,
                    stderr=err,
                    env=env,
                    timeout=TIMEOUT,
                    check=False,
                ).returncode
            except subprocess.TimeoutExpired:
                code = "timeout"
        shutil.rmtree(run / "home", ignore_errors=True)
        if code != 0 or not H.digest(cli, run)["final"]:
            return cli, spec, rep, f"error {code}"
        (run / "done").touch()
    return cli, spec, rep, loaded(cli, run, spec["prompt"])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("work", type=Path)
    ap.add_argument("--stack", type=Path, default=HERE.parent.parent)
    ap.add_argument("--harness", default="claude")
    ap.add_argument("--reps", type=int, default=1)
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    work, stack = a.work.resolve(), a.stack.resolve()
    work.mkdir(parents=True, exist_ok=True)
    H.ENTRY = dict.fromkeys(H.ENTRY, "")
    jobs = []
    for cli in a.harness.split(","):
        home = H.template(cli, "stack", stack, work)
        for n, spec in enumerate(PROMPTS):
            if spec.get("only", cli) == cli:
                jobs += [(cli, n, rep, work, stack, home) for rep in range(1, a.reps + 1)]
    bad = 0
    with cf.ThreadPoolExecutor(a.jobs) as pool:
        for cli, spec, rep, got in pool.map(one, jobs):
            ok = got == ([spec["want"]] if spec["want"] else [])
            bad += not ok
            print(
                "ok  " if ok else "FAIL", cli, rep, f"want={spec['want']} got={got}", spec["prompt"]
            )
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
