#!/usr/bin/env python3
"""Extract the prompts a person typed to agents from local session transcripts.

Reads local transcripts modified within the window across Claude Code
(~/.claude/projects/*/*.jsonl), Codex (~/.codex/sessions/**/*.jsonl), and Antigravity
(~/.gemini/antigravity-cli/brain/*/.system_generated/logs/transcript.jsonl and T3 Code
Antigravity data dirs). Keeps top-level sessions only (no subagents, no eval scratch runs)
and only messages a person typed (no tool results, task notifications, relays, or host notices).

Writes the full result as JSON (--out) and prints a compact digest to stdout.

Usage: extract_sessions.py [--days 14] [--project NAME] [--out PATH]
                           [--projects-dir DIR] [--harness all|claude|codex|antigravity]
"""

import argparse
import json
import os
import re
import statistics
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

HOME = str(Path.home())

# Messages that look like user turns but come from machinery.
AUTOMATED_PREFIXES = (
    "<task-notification",
    "Another Claude session sent a message",
    "This session is being continued from a previous conversation",
    "<relay ",
    "<project_claude_message",
    "[SYSTEM NOTIFICATION",
    "The coordinator sent a message",
    "<local-command-caveat",
    "<local-command-stdout",
    "Caveat: The messages below were generated",
    "[Request interrupted",
    "[T3 Code:",
    "<wake",
    "<cross-session-message",
    "<agent-message",
    "Reply with the single word",
    "# AGENTS.md instructions",
    "<environment_context>",
    "<permissions instructions>",
    "The following is the Codex agent history",
)
# Notices a host posts into a thread on the person's behalf.
AUTOMATED_RE = re.compile(
    r"^Update on (pull|merge) request|which T3 Code is watching for you|^\[T3 Code", re.M
)
STRIP_BLOCKS = re.compile(
    r"<(system-reminder|t3_context|t3_code_instructions|runtime_info|"
    r"pasted_content[^>]*|local-command-stdout)>.*?"
    r"</(system-reminder|t3_context|t3_code_instructions|runtime_info|"
    r"pasted_content|local-command-stdout)>",
    re.S,
)
USER_REQUEST_BLOCK = re.compile(r"<user_request>(.*?)</user_request>", re.S)
PASTE_BLOCK = re.compile(r"<pasted_content[^>]*>(.*?)</pasted_content[^>]*>", re.S)
SLASH = re.compile(r"<command-name>(.*?)</command-name>", re.S)
SLASH_ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.S)
# Project dirs that hold eval runs, skill-creator workspaces and other scratch.
SKIP_PROJECT = re.compile(r"^-private-tmp-|^-tmp-|-workspace-iteration-|skill-snapshot", re.I)
# Integration tests of other tools also start agent sessions.
TEMP_CWD = re.compile(r"^/(private/)?var/folders/|^/tmp/")
SUBAGENT_TOOLS = {"Agent", "Task", "invoke_subagent", "spawn_agent"}


def text_of(content):
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return None
    parts = []
    for b in content:
        if isinstance(b, dict) and b.get("type") == "tool_result":
            return None
        if isinstance(b, dict) and b.get("type") in ("text", "input_text", "output_text"):
            parts.append(b.get("text", ""))
    return "\n".join(parts)


def clean(text):
    pasted = sum(len(m) for m in PASTE_BLOCK.findall(text))
    m = SLASH.search(text)
    if m:
        # The skill body follows the command wrapper; keep only the command and its args.
        a = SLASH_ARGS.search(text)
        args = (a.group(1) if a else "").strip()
        return f"{m.group(1).strip()} {args}".strip(), True, pasted
    req = USER_REQUEST_BLOCK.search(text)
    if req:
        text = req.group(1)
    t = STRIP_BLOCKS.sub("", text)
    t = re.sub(r"\[Attached file [^\]]*\]", "[attached file]", t)
    t = re.sub(r"\[Assistant quote\]\(t3-citation://[^)]*\)", "[quoting the agent]", t)
    t = t.strip()
    is_slash = bool(re.match(r"^[/\$][a-z0-9][a-z0-9:-]*(\s|$)", t))
    return t, is_slash, pasted


def is_human_claude(d):
    if d.get("type") != "user" or d.get("isSidechain") or d.get("isMeta"):
        return False
    origin = (d.get("origin") or {}).get("kind")
    turn = d.get("turnOrigin")
    if "human" in (origin, turn):
        return True
    # T3 Code sends typed prompts through the SDK without an origin field.
    if origin is None and turn == "sdk" and d.get("entrypoint") == "t3-code":
        return True
    # Older CLI sessions carry no origin metadata at all.
    return origin is None and turn is None and d.get("entrypoint") == "cli"


def parse_ts(s):
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None


def finalize_session(
    harness, session_id, project_dir, cwd, branch, entry, first_ts, last_ts, prompts, tc, ac
):
    if not prompts:
        return None
    for i, p in enumerate(prompts):
        nxt = prompts[i + 1]["tool_calls_before"] if i + 1 < len(prompts) else tc
        p["tool_calls_after"] = nxt - p.pop("tool_calls_before")
    minutes = round((last_ts - first_ts).total_seconds() / 60, 1) if first_ts and last_ts else None
    return {
        "harness": harness,
        "session": session_id,
        "project_dir": project_dir,
        "cwd": cwd,
        "branch": branch,
        "entrypoint": entry,
        "start": first_ts.isoformat() if first_ts else None,
        "minutes": minutes,
        "human_prompts": len(prompts),
        "tool_calls": tc,
        "subagents": ac,
        "prompts": prompts,
    }


def scan_claude(path):
    prompts, tool_calls, agent_calls = [], 0, 0
    cwd = branch = entry = first_ts = last_ts = None
    with path.open(errors="ignore") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            ts = parse_ts(d.get("timestamp"))
            if ts and not d.get("isSidechain"):
                first_ts = first_ts or ts
                last_ts = ts
            if d.get("type") == "assistant" and not d.get("isSidechain"):
                for b in (d.get("message") or {}).get("content") or []:
                    if isinstance(b, dict) and b.get("type") == "tool_use":
                        tool_calls += 1
                        name = b.get("name") or ""
                        if name in SUBAGENT_TOOLS or "delegate_task" in name:
                            agent_calls += 1
            if not is_human_claude(d):
                continue
            raw = text_of((d.get("message") or {}).get("content"))
            if raw is None:
                continue
            t, slash, pasted = clean(raw)
            if not t or t.startswith(AUTOMATED_PREFIXES) or AUTOMATED_RE.search(t[:300]):
                continue
            cwd = cwd or d.get("cwd")
            branch = branch or d.get("gitBranch")
            entry = entry or d.get("entrypoint")
            prompts.append(
                {
                    "ts": d.get("timestamp"),
                    "text": t,
                    "chars": len(t),
                    "pasted_chars": pasted,
                    "slash_command": slash,
                    "tool_calls_before": tool_calls,
                }
            )
    return finalize_session(
        "claude",
        path.stem,
        path.parent.name,
        cwd,
        branch,
        entry,
        first_ts,
        last_ts,
        prompts,
        tool_calls,
        agent_calls,
    )


def scan_codex(path):
    prompts, tool_calls, agent_calls = [], 0, 0
    cwd = branch = entry = first_ts = last_ts = session_id = None
    with path.open(errors="ignore") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            ts = parse_ts(d.get("timestamp"))
            if ts:
                first_ts = first_ts or ts
                last_ts = ts
            kind = d.get("type")
            payload = d.get("payload") or {}
            if kind == "session_meta" and isinstance(payload, dict):
                if payload.get("parent_thread_id"):
                    return None
                session_id = session_id or payload.get("id")
                cwd = cwd or payload.get("cwd")
                entry = entry or payload.get("originator") or payload.get("source")
                git_meta = payload.get("git")
                if isinstance(git_meta, dict):
                    branch = branch or git_meta.get("branch")
            elif kind == "response_item" and isinstance(payload, dict):
                ptype = payload.get("type")
                if ptype in ("function_call", "custom_tool_call"):
                    tool_calls += 1
                    name = payload.get("name") or ""
                    if name in SUBAGENT_TOOLS or "delegate_task" in name:
                        agent_calls += 1
                elif ptype == "message" and payload.get("role") == "user":
                    raw = text_of(payload.get("content"))
                    if raw is None:
                        continue
                    t, slash, pasted = clean(raw)
                    if not t or t.startswith(AUTOMATED_PREFIXES) or AUTOMATED_RE.search(t[:300]):
                        continue
                    prompts.append(
                        {
                            "ts": d.get("timestamp"),
                            "text": t,
                            "chars": len(t),
                            "pasted_chars": pasted,
                            "slash_command": slash,
                            "tool_calls_before": tool_calls,
                        }
                    )
    return finalize_session(
        "codex",
        session_id or path.stem,
        "codex",
        cwd,
        branch,
        entry or "codex",
        first_ts,
        last_ts,
        prompts,
        tool_calls,
        agent_calls,
    )


def scan_antigravity(path):
    prompts, tool_calls, agent_calls = [], 0, 0
    cwd = first_ts = last_ts = None
    session_id = path.parents[2].name if len(path.parents) > 2 else path.stem
    with path.open(errors="ignore") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            ts = parse_ts(d.get("created_at"))
            if ts:
                first_ts = first_ts or ts
                last_ts = ts
            kind = d.get("type")
            if kind == "PLANNER_RESPONSE":
                for call in d.get("tool_calls") or []:
                    if not isinstance(call, dict):
                        continue
                    tool_calls += 1
                    name = call.get("name") or call.get("tool_name") or ""
                    if name in SUBAGENT_TOOLS or "delegate_task" in name:
                        agent_calls += 1
            elif kind == "USER_INPUT":
                raw = d.get("content")
                if not isinstance(raw, str):
                    raw = text_of(raw)
                if raw is None:
                    continue
                if not cwd:
                    m = re.search(r"Command Working Directory:\s*(.+)", raw)
                    if m:
                        cwd = m.group(1).strip()
                t, slash, pasted = clean(raw)
                if not t or t.startswith(AUTOMATED_PREFIXES) or AUTOMATED_RE.search(t[:300]):
                    continue
                prompts.append(
                    {
                        "ts": d.get("created_at"),
                        "text": t,
                        "chars": len(t),
                        "pasted_chars": pasted,
                        "slash_command": slash,
                        "tool_calls_before": tool_calls,
                    }
                )
    return finalize_session(
        "antigravity",
        session_id,
        "antigravity",
        cwd,
        None,
        "antigravity",
        first_ts,
        last_ts,
        prompts,
        tool_calls,
        agent_calls,
    )


def place(cwd):
    """Collapse worktree and scratch paths so sessions group by project."""
    if not cwd:
        return "?"
    m = re.search(r"/\.t3/worktrees/([^/]+)/", cwd)
    if m:
        return f"{m.group(1)} (t3 worktree)"
    if re.search(r"/\.t3/scratch/|/scratch[-/]", cwd):
        return "scratch (questions/research)"
    cwd = re.sub(r"/\.claude/worktrees/[^/]+.*$", " (worktree)", cwd)
    return cwd.replace(HOME, "~")


def short(t, n):
    t = " ".join(t.split())
    return t if len(t) <= n else t[: n - 1] + "…"


def median(xs):
    return statistics.median(xs) if xs else 0


def keep_session(s, cut, project):
    if not s or not s["start"]:
        return False
    if s["cwd"] and TEMP_CWD.match(s["cwd"]):
        return False
    if project and project.lower() not in (s["cwd"] or "").lower():
        return False
    parsed = parse_ts(s["start"])
    return bool(parsed and parsed.timestamp() >= cut - 86400)


def collect(projects_dir, days, project, harness="all"):
    cut = time.time() - days * 86400
    sessions = []

    if harness in ("all", "claude") and projects_dir.is_dir():
        for proj in projects_dir.iterdir():
            if not proj.is_dir() or SKIP_PROJECT.search(proj.name):
                continue
            for f in proj.glob("*.jsonl"):
                if f.stat().st_mtime < cut:
                    continue
                s = scan_claude(f)
                if keep_session(s, cut, project):
                    sessions.append(s)

    if harness in ("all", "codex"):
        codex_home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
        codex_sessions = codex_home / "sessions"
        if codex_sessions.is_dir():
            for f in codex_sessions.rglob("*.jsonl"):
                if f.stat().st_mtime < cut:
                    continue
                s = scan_codex(f)
                if keep_session(s, cut, project):
                    sessions.append(s)

    if harness in ("all", "antigravity"):
        agy_roots = [
            Path.home() / ".gemini" / "antigravity-cli" / "brain",
            *(
                p / "antigravity-acp" / "brain"
                for p in (Path.home() / ".t3" / "userdata" / "providers" / "antigravity").glob("*")
                if p.is_dir()
            ),
        ]
        seen_paths = set()
        for root in agy_roots:
            if not root.is_dir():
                continue
            for f in root.glob("*/.system_generated/logs/transcript.jsonl"):
                resolved = f.resolve()
                if resolved in seen_paths or f.stat().st_mtime < cut:
                    continue
                seen_paths.add(resolved)
                s = scan_antigravity(f)
                if keep_session(s, cut, project):
                    sessions.append(s)

    return sorted(sessions, key=lambda s: s["start"])


def summarize(sessions, days):
    all_p = [p for s in sessions for p in s["prompts"]]
    firsts = [s["prompts"][0] for s in sessions]
    follow = [p for s in sessions for p in s["prompts"][1:]]
    return {
        "window_days": days,
        "generated": datetime.now(UTC).isoformat(),
        "sessions": len(sessions),
        "by_harness": sorted(Counter(s.get("harness", "claude") for s in sessions).items()),
        "human_prompts": len(all_p),
        "first_prompt_chars_median": median([p["chars"] for p in firsts]),
        "followup_chars_median": median([p["chars"] for p in follow]),
        "short_followups_under_80": sum(p["chars"] < 80 for p in follow),
        "followups": len(follow),
        "tool_calls_per_prompt_median": median([p["tool_calls_after"] for p in all_p]),
        "sessions_with_subagents": sum(s["subagents"] > 0 for s in sessions),
        "session_minutes_median": median([s["minutes"] or 0 for s in sessions]),
        "single_prompt_sessions": sum(s["human_prompts"] == 1 for s in sessions),
        "slash_command_share": round(
            sum(p["slash_command"] for p in all_p) / max(1, len(all_p)), 2
        ),
        "by_cwd": Counter(place(s["cwd"]) for s in sessions).most_common(25),
        "by_day": sorted(Counter(s["start"][:10] for s in sessions).items()),
        "cwds": sorted({s["cwd"] for s in sessions if s["cwd"]}),
    }


def print_digest(summary, sessions):
    print("# Summary")
    for k, v in summary.items():
        if k != "cwds":
            print(f"{k}: {v}")
    print("\n# Sessions (first prompt, then follow-ups; [tc=N] = tool calls the prompt triggered)")
    for i, s in enumerate(sessions, 1):
        p0 = s["prompts"][0]
        where = (s["cwd"] or "?").replace(HOME, "~")
        harness = s.get("harness", "claude")
        print(
            f"\n[{i}] {s['start'][:16]} [{harness}] {where} | {s['minutes']}m | "
            f"prompts={s['human_prompts']} tools={s['tool_calls']} subagents={s['subagents']}"
        )
        paste = f" +{p0['pasted_chars']} pasted" if p0["pasted_chars"] else ""
        print(f"  > {short(p0['text'], 400)} [tc={p0['tool_calls_after']}{paste}]")
        for p in s["prompts"][1:6]:
            print(f"  >> {short(p['text'], 140)} [tc={p['tool_calls_after']}]")
        if s["human_prompts"] > 6:
            print(f"  >> … {s['human_prompts'] - 6} more follow-ups")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=float, default=14)
    ap.add_argument("--projects-dir", type=Path, default=Path.home() / ".claude" / "projects")
    ap.add_argument(
        "--harness",
        choices=["all", "claude", "codex", "antigravity"],
        default="all",
        help="which harness transcripts to scan (default: all)",
    )
    ap.add_argument("--out", type=Path)
    ap.add_argument("--project", help="keep only sessions whose working directory contains this")
    a = ap.parse_args()

    sessions = collect(a.projects_dir, a.days, a.project, a.harness)
    summary = summarize(sessions, a.days)
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps({"summary": summary, "sessions": sessions}, indent=1))
    print_digest(summary, sessions)
    if a.out:
        print(f"\nFull data: {a.out}")


if __name__ == "__main__":
    sys.exit(main())
