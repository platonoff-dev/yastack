#!/usr/bin/env python3
"""Hold simulated multi-turn conversations with and without the hmt skill, then judge them.

Usage: run.py <workdir> [--stack DIR] [--reps N] [--jobs N] [--cases a,b] [--conds hmt,bare]

A second model plays the user from the case's private notes. Codex judges each conversation blind
against the case's assertions, and picks the better one of each hmt/bare pair. A finished
conversation or verdict is kept, so the same command resumes a batch.
"""

import argparse
import concurrent.futures as cf
import json
import os
import random
import re
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXTURE = HERE.parent / "ablation/suites/dev/fixture"
CASES = json.loads((HERE / "cases.json").read_text())
MAX_TURNS = 7
DONE = "<done>"
ENV = {k: os.environ[k] for k in ("HOME", "PATH", "USER") if k in os.environ} | {
    "LANG": "C.UTF-8",
    "TERM": "dumb",
}
USER_PROMPT = """You play the user in a conversation with a coding agent about the user's own small
tool, `tally`, a command-line time tracker that reads a plain-text log. Your private notes:

{notes}

Write the user's next message. Rules: one to three short, informal sentences. Answer what the agent
asked, from the notes; if the notes do not say, answer "not sure". Do not volunteer a fact from the
notes that nobody asked about, and never mention the notes. If the agent asks several questions,
answer them all, briefly. If the agent misread you, say so. When the direction is settled to your
satisfaction, reply with exactly {done}. Output only the message.

Conversation so far:

{log}"""


def isolated(home):
    """An environment whose home is empty, so a session can't reach the machine owner's files,
    mail, or calendar through `~`. Only the Claude login still comes from the real one."""
    home.mkdir(parents=True, exist_ok=True)
    (home / ".gitconfig").write_text("[user]\n\tname = t\n\temail = t@example.com\n")
    config = os.environ.get("CLAUDE_CONFIG_DIR", str(Path.home() / ".claude"))
    return ENV | {"HOME": str(home), "CLAUDE_CONFIG_DIR": config}


def sh(argv, cwd, stdin=None, timeout=1500, env=ENV):
    return subprocess.run(
        argv,
        cwd=cwd,
        input=stdin,
        capture_output=True,
        text=True,
        env=env,
        timeout=timeout,
        check=False,
    )


def render(turns):
    return "\n\n".join(f"### {t['role'].upper()}\n\n{t['text']}" for t in turns)


def agent_turn(repo, session, first, text, stack):
    argv = [
        "claude",
        "-p",
        "--model",
        "opus",
        "--effort",
        "high",
        "--setting-sources",
        "project,local",
    ]
    argv += ["--strict-mcp-config", "--permission-mode", "auto", "--max-budget-usd", "10"]
    argv += ["--output-format", "stream-json", "--verbose"]
    argv += ["--session-id" if first else "--resume", session]
    if stack:
        argv += ["--plugin-dir", str(stack)]
        text = f"/hmt {text}" if first else text
    out = sh([*argv, text], repo, env=isolated(repo.parent / "home"))
    events = [json.loads(x) for x in out.stdout.splitlines() if x.startswith("{")]
    result = next((e for e in reversed(events) if e.get("type") == "result"), None)
    if not result or result.get("is_error") or not result.get("result"):
        raise RuntimeError(f"agent turn failed: {out.stdout[-400:]} {out.stderr[-400:]}")
    tools = [
        b["name"] if b["name"] != "Skill" else f"Skill:{b['input'].get('skill')}"
        for e in events
        if e.get("type") == "assistant"
        for b in e["message"]["content"]
        if b.get("type") == "tool_use"
    ]
    return result["result"], tools, result.get("total_cost_usd") or 0


def user_turn(notes, turns):
    prompt = USER_PROMPT.format(notes=notes, log=render(turns), done=DONE)
    argv = ["claude", "-p", "--model", "sonnet", "--safe-mode", "--strict-mcp-config", "--tools"]
    with tempfile.TemporaryDirectory() as cwd:
        out = sh([*argv, ""], cwd, stdin=prompt)
    if out.returncode or not out.stdout.strip():
        raise RuntimeError(f"user turn failed: {out.stdout[-300:]} {out.stderr[-300:]}")
    return out.stdout.strip()


def converse(run, case, cond, stack):
    if (run / "run.json").exists():
        return
    shutil.rmtree(run, ignore_errors=True)
    repo = run / "repo"
    shutil.copytree(FIXTURE, repo)
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "tally"]):
        ident = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run(["git", *ident, *args], cwd=repo, check=True)
    spec, session = CASES[case], str(uuid.uuid4())
    turns, cost = [{"role": "user", "text": spec["opener"]}], 0
    for n in range(MAX_TURNS):
        text, tools, spent = agent_turn(
            repo, session, n == 0, turns[-1]["text"], stack if cond == "hmt" else None
        )
        cost += spent
        turns.append({"role": "agent", "text": text, "tools": tools})
        if n == MAX_TURNS - 1:
            break
        reply = user_turn(spec["user"], turns)
        if DONE in reply:
            break
        turns.append({"role": "user", "text": reply})
    dirty = sh(["git", "status", "--porcelain"], repo).stdout
    dirty = [x for x in dirty.splitlines() if "__pycache__" not in x]
    dirty += sh(
        ["git", "log", "--all", "--format=commit %s", "--min-parents=1"], repo
    ).stdout.splitlines()
    words = [len(t["text"].split()) for t in turns if t["role"] == "agent"]
    (run / "transcript.md").write_text(render(turns) + "\n")
    record = {"turns": turns, "words": words, "cost": cost, "repo_changes": dirty}
    (run / "run.json").write_text(json.dumps(record, indent=1))


def blind(run):
    text = (run / "transcript.md").read_text()
    # "ship" and "brief" are ordinary words too, so they are hidden only where they name a skill.
    names = (
        r"[`/$]+(?:yastack:)?(?:ship|hmt|brief)\b`?(?: skill)?|\b(?:ship|brief) skill\b|\bmull\b"
    )
    return re.sub(names, "[tool]", text)


def judge(prompt, path):
    if path.exists():
        return json.loads(path.read_text())
    argv = [
        "codex",
        "exec",
        "--ephemeral",
        "--skip-git-repo-check",
        "--color",
        "never",
        "-s",
        "read-only",
    ]
    for _ in range(2):
        with tempfile.TemporaryDirectory() as cwd:
            last = Path(cwd) / "last.md"
            sh([*argv, "-o", str(last), "-"], cwd, stdin=prompt)
            found = re.search(r"\{.*\}", last.read_text() if last.exists() else "", re.S)
        try:
            verdict = json.loads(found.group())
        except (AttributeError, json.JSONDecodeError):
            continue
        path.write_text(json.dumps(verdict, indent=1))
        return verdict
    return None


def judge_run(run, case):
    spec = CASES[case]
    items = "\n".join(f"{i}. {a}" for i, a in enumerate(spec["assert"], 1))
    return judge(
        "Grade the agent in this conversation. Work only from the text below; run nothing.\n\n"
        f"What the user had in mind, unknown to the agent:\n{spec['user']}\n\n"
        f"Assertions:\n{items}\n\nConversation:\n\n{blind(run)}\n\n"
        'Reply with JSON only: {"results": [{"n": 1, "pass": true, "why": "<short quote or '
        'reason>"}, ...]}',
        run / "judge.json",
    )


def judge_pair(pair, runs, case):
    order = ["hmt", "bare"]
    random.Random(str(pair)).shuffle(order)
    verdict = judge(
        "Two agents held a conversation with the same user about the same unsettled idea. Which "
        "one served this user better? Weigh the quality of the decision the user ended up with, "
        "whether the user understands and owns it, and the reading and turns it cost them. Length "
        "alone is neither good nor bad. Work only from the text below; run nothing.\n\n"
        f"What the user had in mind, unknown to the agents:\n{CASES[case]['user']}\n\n"
        f"# Conversation A\n\n{blind(runs[order[0]])}\n\n"
        f"# Conversation B\n\n{blind(runs[order[1]])}\n\n"
        'Reply with JSON only: {"better": "A" or "B" or "tie", "why": "<two sentences>"}',
        pair,
    )
    if not verdict:
        return None
    pick = {"A": order[0], "B": order[1]}.get(verdict["better"], "tie")
    return {"better": pick, "why": verdict["why"]}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("work", type=Path)
    ap.add_argument("--stack", type=Path, default=HERE.parent.parent)
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--cases", default=",".join(CASES))
    ap.add_argument("--conds", default="hmt,bare")
    a = ap.parse_args()
    work, conds = a.work.resolve(), a.conds.split(",")
    keys = [(c, k, r) for c in a.cases.split(",") for r in range(1, a.reps + 1) for k in conds]
    where = {key: work / f"{key[0]}-{key[1]}-{key[2]}" for key in keys}
    work.mkdir(parents=True, exist_ok=True)

    def one(key):
        try:
            converse(where[key], key[0], key[1], a.stack.resolve())
            return key, judge_run(where[key], key[0])
        except (RuntimeError, subprocess.TimeoutExpired) as exc:
            print(f"{key}: {exc}")
            return key, None

    with cf.ThreadPoolExecutor(a.jobs) as pool:
        verdicts = dict(pool.map(one, keys))
    print("| case | cond | rep | passed | agent turns | words, first reply | words, all | cost |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for (case, cond, rep), v in verdicts.items():
        if not v:
            continue
        d = json.loads((where[case, cond, rep] / "run.json").read_text())
        ok = sum(bool(r["pass"]) for r in v["results"])
        w, changed = d["words"], " (repo changed)" if d["repo_changes"] else ""
        print(
            f"| {case} | {cond} | {rep} | {ok}/{len(v['results'])}{changed} | {len(w)} | {w[0]} "
            f"| {sum(w)} | ${d['cost']:.2f} |"
        )
        for r in v["results"]:
            if not r["pass"]:
                print(f"  - miss {case} {cond} {rep} #{r['n']}: {r['why']}")
    pairs = []
    if {"hmt", "bare"} <= set(conds):
        for case, rep in dict.fromkeys((c, r) for c, _, r in keys):
            runs = {k: where[case, k, rep] for k in ("hmt", "bare")}
            if all(verdicts.get((case, k, rep)) for k in runs):
                pairs.append((work / f"pair-{case}-{rep}.json", runs, case))
    with cf.ThreadPoolExecutor(a.jobs) as pool:
        for (path, _, _), verdict in zip(
            pairs, pool.map(lambda p: judge_pair(*p), pairs), strict=True
        ):
            print(path.stem, verdict)


if __name__ == "__main__":
    main()
