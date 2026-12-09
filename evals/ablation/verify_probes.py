#!/usr/bin/env python3
"""Check a suite's probes: each goal probe fails on the base fixture, and every probe passes on
the reference solution. Probes named `keep_*` are guards: they must pass on both.

Usage: verify_probes.py <suite_dir> [task ...]. Exits 1 on any violation.

Suite layout (see README.md):
  fixture/                  the project, committed as one initial commit
  setup.sh                  optional, run once in the fresh fixture repo (may add history commits)
  suite.json                {"package": "<pkg>", "allowed": ["<pkg>/", "tests/", "README.md"]}
  tasks.json                {"<task>": "<prompt>" | {"prompt": str, "remote": bool,
                                                     "code_change": bool}}
  probes.py                 probes.py <task> <repo> <final.txt> -> JSON {probe: bool}
  reference/<task>/         files overlaid on the fixture to make the reference solution
  reference/<task>.msg      optional commit message for the reference commit
  reference/<task>.final.txt  optional final message of the reference session
  reference/<task>.post.sh  optional, run in the repo after the reference commit (e.g. a push)

A task with "remote": true gets a bare clone at <run>/remote.git as `origin`; probes find it at
<repo>/../remote.git. Otherwise the repo has no remote.
"""

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

G = ["git", "-c", "user.name=dev", "-c", "user.email=dev@example.invalid"]


def sh(cmd, cwd):
    subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True)


def base_repo(suite, root):
    """Build the fixture repo once, as ablate.sh does."""
    fx = root / "fixture"
    shutil.copytree(suite / "fixture", fx, ignore=shutil.ignore_patterns("__pycache__"))
    sh(["git", "init", "-q", "-b", "main"], fx)
    sh(G + ["add", "-A"], fx)
    sh(G + ["commit", "-qm", "initial import"], fx)
    if (suite / "setup.sh").exists():
        ident = {
            f"GIT_{r}_{k}": v
            for r in ("AUTHOR", "COMMITTER")
            for k, v in (("NAME", "dev"), ("EMAIL", "dev@example.invalid"))
        }
        subprocess.run(
            ["bash", str(suite / "setup.sh")], cwd=fx, check=True, env=dict(os.environ, **ident)
        )
    return fx


def run_dir(fx, root, name, remote):
    run = root / name
    run.mkdir()
    sh(["git", "clone", "-q", str(fx), str(run / "repo")], root)
    sh(["git", "remote", "remove", "origin"], run / "repo")
    if remote:
        sh(["git", "clone", "-q", "--bare", str(fx), str(run / "remote.git")], root)
        sh(["git", "remote", "add", "origin", str(run / "remote.git")], run / "repo")
        sh(["git", "fetch", "-q", "origin"], run / "repo")
        sh(["git", "branch", "-q", "-u", "origin/main"], run / "repo")
    return run


def probe(suite, task, run, final):
    (run / "final.txt").write_text(final)
    out = subprocess.run(
        [sys.executable, str(suite / "probes.py"), task, str(run / "repo"), str(run / "final.txt")],
        capture_output=True,
        text=True,
        timeout=600,
    )
    if out.returncode != 0:
        sys.exit(f"{task}: probes.py failed:\n{out.stderr}")
    return json.loads(out.stdout)


def main():
    suite = pathlib.Path(sys.argv[1]).resolve()
    tasks = json.loads((suite / "tasks.json").read_text())
    names = sys.argv[2:] or list(tasks)
    bad = []
    with tempfile.TemporaryDirectory() as d:
        root = pathlib.Path(d)
        fx = base_repo(suite, root)
        for task in names:
            spec = tasks[task] if isinstance(tasks[task], dict) else {"prompt": tasks[task]}
            remote = spec.get("remote", False)
            base = probe(suite, task, run_dir(fx, root, f"{task}-base", remote), "")
            run = run_dir(fx, root, f"{task}-ref", remote)
            ref = suite / "reference"
            if spec.get("code_change", True):
                shutil.copytree(ref / task, run / "repo", dirs_exist_ok=True)
                msg = ref / f"{task}.msg"
                sh(G + ["add", "-A"], run / "repo")
                sh(
                    G + ["commit", "-qm", msg.read_text().strip() if msg.exists() else "reference"],
                    run / "repo",
                )
            if (ref / f"{task}.post.sh").exists():
                sh(["bash", str(ref / f"{task}.post.sh")], run / "repo")
            final = ref / f"{task}.final.txt"
            got = probe(suite, task, run, final.read_text() if final.exists() else "")
            for p in sorted(set(base) | set(got)):
                keep = p.startswith("keep_")
                ok_base = base.get(p) is keep
                ok_ref = got.get(p) is True
                if not (ok_base and ok_ref):
                    bad.append(f"{task}.{p}: base={base.get(p)} ref={got.get(p)}")
            goal = sum(not p.startswith("keep_") for p in got)
            print(f"{task}: {len(got)} probes ({goal} goal, {len(got) - goal} keep)")
    for b in bad:
        print("FAIL", b)
    print("OK" if not bad else f"{len(bad)} violations")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
