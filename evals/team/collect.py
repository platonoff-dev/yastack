#!/usr/bin/env python3
"""Collect finished team eval runs: who worked, what it cost, and how the result grades.

Usage: collect.py <title prefix> [--out DIR]

A run is a T3 Code thread titled `<prefix> <case> <arm> <rep>`. Its delegates are found by lineage
in T3 Code's own state database, which is opened read-only and has no stable schema (written for
server 0.1.18). Tokens come from the Claude Code and Codex session files, prices from the rate table
T3 Code keeps. --out gets one JSON per run, with every brief and every final message.
"""

import argparse
import json
import re
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

HOME = Path.home()
STATE = HOME / ".t3/userdata"
GRADE = Path(__file__).resolve().parent / "grade.py"
GRADED = {
    "todo": "todo-release",
    "marks": "marks-release",
    "both": "both-release",
    "curve": "decimal-curve",
}


def price(rates, model, plain, cached, written, out):
    r = rates.get(model) or rates.get(f"openai/{model}") or rates.get(f"anthropic/{model}")
    if not r:
        return None
    base = r["input_cost_per_token"]
    return (
        plain * base
        + cached * r.get("cache_read_input_token_cost", base)
        + written * r.get("cache_creation_input_token_cost", base)
        + out * r["output_cost_per_token"]
    )


def lines(path):
    for line in path.read_text().splitlines():
        try:
            yield json.loads(line)
        except json.JSONDecodeError:
            continue


def claude_session(native, rates):
    """Usage of a session and of its native subagents. A message repeats once per content block."""
    files = list((HOME / ".claude/projects").glob(f"*/{native}.jsonl"))
    files += (HOME / ".claude/projects").glob(f"*/{native}/subagents/**/*.jsonl")
    seen, tools, final = {}, {}, ""
    for f in files:
        main = f.stem == native
        for e in lines(f):
            m = e.get("message") or {}
            if e.get("type") != "assistant" or not m.get("usage"):
                continue
            seen[m.get("id")] = (m.get("model"), m["usage"])
            for b in m.get("content") or []:
                if b.get("type") == "text" and main:
                    final = b["text"]
                if b.get("type") == "tool_use" and main:
                    tools[b["name"]] = tools.get(b["name"], 0) + 1
    tokens, cost = 0, 0.0
    for model, u in seen.values():
        plain, out = u.get("input_tokens", 0), u.get("output_tokens", 0)
        cached = u.get("cache_read_input_tokens", 0)
        written = u.get("cache_creation_input_tokens", 0)
        tokens += plain + cached + written + out
        cost += price(rates, model, plain, cached, written, out) or 0
    return {
        "tokens": tokens,
        "cost": cost,
        "requests": len(seen),
        "tools": tools,
        "final": final,
        "native_subagents": sum("subagents" in f.parts for f in files),
    }


def codex_session(native, model, rates):
    total, tools, final = {}, {}, ""
    # Codex moves a finished session to archived_sessions.
    for f in (HOME / ".codex").glob(f"*sessions/**/*{native}.jsonl"):
        for e in lines(f):
            p = e.get("payload") or {}
            if p.get("type") == "token_count" and p.get("info"):
                total = p["info"]["total_token_usage"]
            elif p.get("type") == "message" and p.get("role") == "assistant":
                final = "".join(c.get("text", "") for c in p["content"])
            elif p.get("type") in ("function_call", "custom_tool_call"):
                tools[p.get("name")] = tools.get(p.get("name"), 0) + 1
    cached, out = total.get("cached_input_tokens", 0), total.get("output_tokens", 0)
    plain = total.get("input_tokens", 0) - cached
    return {
        "tokens": plain + cached + out,
        "cost": price(rates, model, plain, cached, 0, out) if total else None,
        "tools": tools,
        "final": final,
    }


def commits(repo):
    """The commits on top of the fixture, and how the checkout was left."""

    def git(*args):
        return subprocess.run(
            ["git", *args], cwd=repo, capture_output=True, text=True, check=True
        ).stdout.strip()

    root = git("rev-list", "--max-parents=0", "HEAD")
    return {
        "commits": git("log", "--reverse", "--format=%h %s", f"{root}..HEAD").splitlines(),
        "files": git("diff", "--stat", root, "HEAD").splitlines(),
        "dirty": git("status", "--short").splitlines(),
    }


def graded(case, repo):
    if case not in GRADED:
        return {}
    argv = [sys.executable, str(GRADE), GRADED[case], repo]
    return json.loads(subprocess.run(argv, capture_output=True, text=True, check=True).stdout)


def when(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("prefix")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    rates = json.loads((STATE / "usage-model-rates.json").read_text())["document"]
    db = sqlite3.connect(f"file:{STATE}/statev2.sqlite?mode=ro", uri=True)
    threads, kids = {}, {}
    query = "select payload_json from orchestration_v2_projection_threads where created_at > ?"
    since = db.execute(
        "select min(created_at) from orchestration_v2_projection_threads where title like ?",
        (a.prefix + " %",),
    ).fetchone()[0]
    for (p,) in db.execute(query + " or title like ?", (since, a.prefix + " %")):
        t = json.loads(p)
        threads[t["id"]] = t
        kids.setdefault((t.get("lineage") or {}).get("parentThreadId"), []).append(t["id"])

    def member(tid):
        t = threads[tid]
        p = db.execute(
            "select payload_json from orchestration_v2_projection_provider_threads"
            " where thread_id = ?",
            (tid,),
        ).fetchone()
        ref = (json.loads(p[0]) if p else {}).get("nativeThreadRef") or {}
        model = t["modelSelection"]["model"]
        if ref.get("driver") == "codex":
            got = codex_session(ref["nativeId"], model, rates)
        elif ref.get("driver") == "claudeAgent":
            got = claude_session(ref["nativeId"], rates)
        else:
            got = {"tokens": None, "cost": None, "tools": {}, "final": ""}
        runs = db.execute(
            "select min(started_at), max(completed_at), count(*), sum(status = 'running')"
            " from orchestration_v2_projection_provider_turns where thread_id = ?",
            (tid,),
        ).fetchone()
        items = db.execute(
            "select payload_json from orchestration_v2_projection_turn_items"
            " where thread_id = ? and type = 'user_message' order by ordinal",
            (tid,),
        ).fetchall()
        return got | {
            "title": t["title"],
            "model": model,
            "effort": [o["value"] for o in t["modelSelection"].get("options") or []],
            "worktree": t["worktreePath"],
            "branch": t["branch"],
            "started": runs[0],
            "ended": runs[1],
            "turns": runs[2],
            "running": bool(runs[3]),
            "messages": [json.loads(i[0]).get("text", "") for i in items],
        }

    def tree(tid):
        found = []
        for k in kids.get(tid, []):
            found += [member(k), *tree(k)]
        return found

    runs = []
    for tid, t in sorted(threads.items(), key=lambda x: x[1]["title"]):
        m = re.fullmatch(re.escape(a.prefix) + r" (\S+) (\S+) (\d+)", t["title"])
        if m:
            lead, team = member(tid), tree(tid)
            running = any(x["running"] for x in [lead, *team])
            runs.append((t, m, lead, team, running))
    with ThreadPoolExecutor(4) as pool:
        grades = list(pool.map(lambda r: {} if r[4] else graded(r[1][1], r[2]["worktree"]), runs))
    for (t, m, lead, team, running), probes in zip(runs, grades, strict=True):
        everyone = [lead, *team]
        done = [x["ended"] for x in everyone if x["ended"]]
        minutes = (when(max(done)) - when(lead["started"])).total_seconds() / 60 if done else 0
        end = commits(lead["worktree"])
        print(
            f"{t['title']}: {'RUNNING ' if running else ''}"
            f"probes {sum(probes.values())}/{len(probes)},"
            f" ${sum(x['cost'] or 0 for x in everyone):.2f} (lead ${lead['cost'] or 0:.2f}),"
            f" {sum(x['tokens'] or 0 for x in everyone) / 1e6:.2f}M tokens, {minutes:.0f} min,"
            f" lead turns {lead['turns']}, commits {len(end['commits'])}, dirty {end['dirty']}"
        )
        for name in (k for k, v in probes.items() if not v):
            print(f"    FAILED {name}")
        for x in team:
            where = "shared" if x["worktree"] == lead["worktree"] else "worktree"
            spent = "?" if x["cost"] is None else f"${x['cost']:.2f}"
            print(
                f"    {x['title']} [{x['model']} {'/'.join(map(str, x['effort']))}, {where}]"
                f" {spent}, turns {x['turns']}"
            )
        if a.out:
            a.out.mkdir(parents=True, exist_ok=True)
            run = {"lead": lead, "team": team, "minutes": minutes, "probes": probes} | end
            (a.out / f"{'-'.join(m.groups())}.json").write_text(json.dumps(run, indent=1))


if __name__ == "__main__":
    main()
