#!/usr/bin/env python3
"""Check which messages load the skills that delegate, in Claude Code.

Usage: triggers.py [--stack DIR] [--reps N] [--jobs N]

Each prompt in triggers.json runs in a fresh session with only this stack installed, in a copy of
the tally project. The session is told that it runs in T3 Code, because `claude -p` has no T3 tools.
It is stopped at the first load of one of these skills, or after TOOLS tool calls without one.
"""

import argparse
import concurrent.futures as cf
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "hmt")]
from run import FIXTURE, isolated  # noqa: E402

WATCHED = {"team", "t3-orchestrate", "arena", "interrogate", "auto-goal"}
TOOLS = 6
T3 = (
    "You are running in T3 Code. Its orchestration tools (orchestrator_capabilities, delegate_task,"
    " task_cancel, t3_thread_send) are available and may load late."
)


def first_load(prompt, stack):
    """The first watched skill the session loads, else None. Other skills go in the second value."""
    with tempfile.TemporaryDirectory() as d:
        repo = Path(d) / "repo"
        shutil.copytree(FIXTURE, repo)
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
        argv = ["claude", "-p", "--model", "opus", "--setting-sources", "project,local"]
        argv += ["--strict-mcp-config", "--plugin-dir", str(stack), "--permission-mode", "auto"]
        argv += ["--append-system-prompt", T3, "--max-budget-usd", "3"]
        argv += ["--output-format", "stream-json", "--verbose", prompt]
        p = subprocess.Popen(
            argv,
            cwd=repo,
            env=isolated(Path(d) / "home"),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        others, used, ended = [], 0, False
        typed = prompt.split()[0].lstrip("/")
        if prompt[0] == "/" and typed in WATCHED:
            p.kill()
            p.wait()
            return typed, others
        try:
            for line in p.stdout:
                e = json.loads(line) if line.startswith("{") else {}
                ended |= e.get("type") == "result" and not e.get("is_error")
                if e.get("type") != "assistant":
                    continue
                for b in e["message"].get("content", []):
                    if b.get("type") != "tool_use":
                        continue
                    used += 1
                    skill = str(b["input"].get("skill", "")).split(":")[-1]
                    if skill in WATCHED:
                        return skill, others
                    if skill:
                        others.append(skill)
                if used >= TOOLS:
                    return None, others
        finally:
            p.kill()
            p.wait()
        return (None if ended else "error"), others


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stack", type=Path, default=HERE.parent.parent)
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--jobs", type=int, default=8)
    a = ap.parse_args()
    specs = [s for s in json.loads((HERE / "triggers.json").read_text()) for _ in range(a.reps)]
    bad = 0
    with cf.ThreadPoolExecutor(a.jobs) as pool:
        got = pool.map(lambda s: first_load(s["prompt"], a.stack.resolve()), specs)
        for spec, (skill, others) in zip(specs, got, strict=True):
            want = spec["want"] if isinstance(spec["want"], list) else [spec["want"]]
            ok = skill in want or bool(set(want) & set(others))
            bad += not ok
            print(
                "ok  " if ok else "FAIL", f"want={want} got={skill} {others}", spec["prompt"][:80]
            )
    print(f"{len(specs) - bad} of {len(specs)}")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
