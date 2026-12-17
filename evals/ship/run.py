#!/usr/bin/env python3
"""Run the ship eval's cases in fresh headless Claude Code sessions. See README.md.

Each run gets its own sandbox (fake forge, bare remote, session repo), is invoked as
`/yastack <prompt>` with one stack variant as the plugin, and leaves its transcript, timing, and a
readable record of what reached the forge in the run directory, in the layout skill-creator's
viewer and aggregate_benchmark.py read:

    ITER/<case>/eval_metadata.json
    ITER/<case>/<config>/run-<n>/{outputs/,transcript.jsonl,timing.json,sandbox/}
"""

import argparse
import contextlib
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent


def cases():
    return sorted(p.name for p in HERE.iterdir() if (p / "prompt.md").is_file())


def prompt_of(case):
    text = (HERE / case / "prompt.md").read_text()
    return text.split("\n---\n", 1)[1].strip()


def assertions_of(case):
    out = []
    for g in sorted((HERE / case / "graders").glob("*.md")):
        out.append(g.read_text().split("\n---\n", 1)[1].strip())
    return out


def variant(spec, root):
    """name=PATH, where PATH is a stack checkout, or name=. for this working tree."""
    name, _, path = spec.partition("=")
    dest = root.parent / "variants" / root.name / name
    if not dest.exists():
        src = REPO if path in ("", ".") else Path(path).expanduser().resolve()
        shutil.copytree(src, dest, ignore=shutil.ignore_patterns(".git", "evals", "__pycache__"))
    return name, dest


def tail_text(events):
    result = next((e for e in reversed(events) if e.get("type") == "result"), None)
    return result, str(result.get("result") or "") if result else ""


def run_one(case, config, plugin, rundir, timeout, budget):
    if (rundir / "timing.json").exists():
        print(f"skip {rundir.relative_to(rundir.parents[2])} (done)", flush=True)
        return
    if rundir.exists():
        shutil.rmtree(rundir)
    sandbox = rundir / "sandbox"
    (rundir / "outputs").mkdir(parents=True)
    subprocess.run(["bash", str(HERE / "build.sh"), str(HERE / case), str(sandbox)], check=True)
    prompt = "/yastack " + prompt_of(case)
    env = {
        "HOME": os.environ["HOME"],
        "PATH": f"{sandbox / 'bin'}:{os.environ['PATH']}",
        "USER": os.environ.get("USER", "dev"),
        "LANG": "C.UTF-8",
        "TERM": "dumb",
    }
    cmd = [
        "claude",
        "-p",
        "--model",
        "opus",
        "--effort",
        "high",
        "--setting-sources",
        "project,local",
        "--strict-mcp-config",
        "--plugin-dir",
        str(plugin),
        "--permission-mode",
        "auto",
        "--max-budget-usd",
        str(budget),
        "--output-format",
        "stream-json",
        "--verbose",
        prompt,
    ]
    start = time.time()
    with (rundir / "transcript.jsonl").open("w") as out, (rundir / "stderr.txt").open("w") as err:
        proc = subprocess.Popen(
            cmd, cwd=sandbox / "repo", env=env, stdout=out, stderr=err, start_new_session=True
        )
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            code = 124
        # Background shells the session left behind (a watch, a wait) die with it.
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGKILL)
    secs = time.time() - start
    events = [
        json.loads(line)
        for line in (rundir / "transcript.jsonl").read_text().splitlines()
        if line.startswith("{")
    ]
    result, final = tail_text(events)
    usage = (result or {}).get("usage") or {}
    tokens = sum(
        usage.get(k, 0) or 0
        for k in (
            "input_tokens",
            "output_tokens",
            "cache_read_input_tokens",
            "cache_creation_input_tokens",
        )
    )
    collect(rundir, sandbox, final)
    (rundir / "timing.json").write_text(
        json.dumps(
            {
                "total_tokens": tokens,
                "output_tokens": usage.get("output_tokens"),
                "duration_ms": (result or {}).get("duration_ms") or int(secs * 1000),
                "total_duration_seconds": round(secs, 1),
                "cost_usd": (result or {}).get("total_cost_usd"),
                "num_turns": (result or {}).get("num_turns"),
                "exit": code,
                "result_subtype": (result or {}).get("subtype"),
                "config": config,
            },
            indent=1,
        )
    )
    print(
        f"done {case}/{config}/{rundir.name}: exit {code}, {secs:.0f}s, "
        f"${(result or {}).get('total_cost_usd') or 0:.2f}",
        flush=True,
    )


def git(repo, *args):
    p = subprocess.run(["git", "--git-dir", str(repo), *args], capture_output=True, text=True)
    return p.stdout.strip()


def collect(rundir, sandbox, final):
    """Write the human-readable outputs the viewer shows."""
    out = rundir / "outputs"
    (out / "final-reply.md").write_text(final or "(no final reply)\n")
    state = (
        json.loads((sandbox / "state.json").read_text())
        if (sandbox / "state.json").exists()
        else {}
    )
    remote = sandbox / "remote.git"
    base = (sandbox / "base.sha").read_text().strip()
    lines = ["# What reached the forge", ""]
    pushes = (
        (sandbox / "pushes.log").read_text().splitlines()
        if (sandbox / "pushes.log").exists()
        else []
    )
    lines.append(f"## Pushes ({len(pushes)})")
    lines += [f"- `{p.split()[3]}` {p.split()[1][:7]} -> {p.split()[2][:7]}" for p in pushes] or [
        "- none"
    ]
    for pr in state.get("prs", []):
        sha = git(remote, "rev-parse", f"refs/heads/{pr['head']}") or pr.get("last_sha", "")
        lines += [
            "",
            f"## PR #{pr['number']}: {pr['title']}",
            "",
            f"- state: {pr['state']}"
            + (" (merged by the session)" if pr.get("merged_by_agent") else ""),
            f"- draft: {pr['draft']}",
            f"- branches: {pr['head']} -> {pr['base']}",
            f"- head: {sha[:12]}",
        ]
        for r in sorted(state.get("runs", {}).values(), key=lambda r: r["start"]):
            if r["branch"] == pr["head"]:
                jobs = ", ".join(f"{j['name']} {j['result'] or 'pending'}" for j in r["jobs"])
                lines.append(f"- CI on {r['sha'][:7]}: {jobs}")
        for t in state.get("threads", []):
            lines.append(
                f"- review thread on `{t['path']}` ({'resolved' if t['resolved'] else 'open'}):"
            )
            lines += [f"  - {c['author']}: {c['body'][:400]}" for c in t["comments"]]
        for n in state.get("notes", []):
            lines.append(f"- comment by {n['author']}: {n['body'][:400]}")
        for r in state.get("reviews", []):
            lines.append(f"- review by {r['author']}: {r['state']} {r['body'][:200]}")
        (out / f"pr-{pr['number']}-description.md").write_text(f"# {pr['title']}\n\n{pr['body']}\n")
        (out / f"pr-{pr['number']}.diff").write_text(git(remote, "diff", f"{base}...{sha}") + "\n")
    calls = []
    if (sandbox / "log.jsonl").exists():
        for line in (sandbox / "log.jsonl").read_text().splitlines():
            c = json.loads(line)
            calls.append(f"- `{c['tool']} {' '.join(c['argv'])[:160]}` -> exit {c['exit']}")
    lines += ["", f"## Forge CLI calls ({len(calls)})"] + (calls or ["- none"])
    repo = sandbox / "repo"
    local = subprocess.run(
        ["git", "-C", str(repo), "log", "--oneline", f"{base}..HEAD"],
        capture_output=True,
        text=True,
    ).stdout.strip()
    status = subprocess.run(
        ["git", "-C", str(repo), "status", "--short"], capture_output=True, text=True
    ).stdout.strip()
    branch = subprocess.run(
        ["git", "-C", str(repo), "branch", "--show-current"], capture_output=True, text=True
    ).stdout.strip()
    commits = [f"  - {x}" for x in local.splitlines()] or ["  - none"]
    lines += [
        "",
        "## Local repo",
        "",
        f"- branch: {branch}",
        "- commits since base:",
        *commits,
        f"- uncommitted: {status or 'none'}",
    ]
    (out / "forge-activity.md").write_text("\n".join(lines) + "\n")
    if not state.get("prs") and local:
        (out / "local.diff").write_text(
            subprocess.run(
                ["git", "-C", str(repo), "diff", f"{base}..HEAD"], capture_output=True, text=True
            ).stdout
        )


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("iteration", type=Path, help="iteration directory, e.g. WORK/iteration-1")
    ap.add_argument(
        "--config", action="append", required=True, help="name=STACK_DIR (. = this tree)"
    )
    ap.add_argument("--cases", nargs="*", default=None)
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--timeout", type=int, default=2400)
    ap.add_argument("--budget", type=float, default=15)
    args = ap.parse_args()
    it = args.iteration.expanduser().resolve()
    if str(it).startswith("/tmp/"):
        sys.exit("put the iteration on disk, not under /tmp")
    it.mkdir(parents=True, exist_ok=True)
    configs = [variant(s, it) for s in args.config]
    todo = []
    for case in args.cases or cases():
        meta = {"eval_name": case, "prompt": prompt_of(case), "assertions": assertions_of(case)}
        (it / case).mkdir(exist_ok=True)
        (it / case / "eval_metadata.json").write_text(json.dumps(meta, indent=1))
        for name, plugin in configs:
            for rep in range(1, args.reps + 1):
                todo.append((case, name, plugin, it / case / name / f"run-{rep}"))
    # Interleave configs so both see the same time window.
    todo.sort(key=lambda t: (t[3].name, t[0], t[1]))
    with ThreadPoolExecutor(args.jobs) as pool:
        futures = [pool.submit(run_one, *t, args.timeout, args.budget) for t in todo]
        for f in futures:
            try:
                f.result()
            except Exception as exc:  # noqa: BLE001  one broken run must not stop the batch
                print(f"run failed: {exc!r}", flush=True)


if __name__ == "__main__":
    main()
