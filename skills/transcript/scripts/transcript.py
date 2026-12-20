#!/usr/bin/env python3
"""Find and read the active run's transcript across Claude Code, Antigravity, and Codex.

transcript.py path [--harness antigravity|claude-code|codex]
    Print the absolute path of this run's transcript. Exit 1 if it cannot be found exactly.
transcript.py subagents FILE
    Print the transcripts of subagents that FILE's run spawned.
transcript.py digest FILE [--from N] [--width W]
    Print one numbered line per message or tool call. Cite the number, open the raw
    record with: sed -n '<N>p' FILE
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

CLAUDE_VAR = "CLAUDE_CODE_SESSION_ID"
AGY_VAR = "ANTIGRAVITY_CONVERSATION_ID"
CODEX_VARS = ("CODEX_THREAD_ID", "CODEX_SESSION_ID")
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)


def find_antigravity(conv_id):
    roots = []
    if os.environ.get("ANTIGRAVITY_APP_DATA_DIR"):
        roots.append(Path(os.environ["ANTIGRAVITY_APP_DATA_DIR"]))
    roots.append(Path.home() / ".gemini" / "antigravity-cli")
    matches = []
    seen = set()
    for root in roots:
        candidate = root / "brain" / conv_id / ".system_generated" / "logs" / "transcript.jsonl"
        resolved = candidate.resolve()
        if candidate.is_file() and resolved not in seen:
            seen.add(resolved)
            matches.append(candidate)
    if len(matches) != 1:
        sys.exit(
            f"transcript: expected one Antigravity transcript for {AGY_VAR}={conv_id}, "
            f"found {len(matches)}"
        )
    return matches[0]


def find_claude(run_id):
    home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    matches = sorted(home.glob(f"projects/*/{run_id}.jsonl"))
    if len(matches) != 1:
        sys.exit(
            f"transcript: expected one Claude transcript for {CLAUDE_VAR}={run_id}, "
            f"found {len(matches)}"
        )
    return matches[0]


def find_codex(run_id, var_name):
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    matches = sorted(
        {
            *home.glob(f"sessions/**/*-{run_id}.jsonl"),
            *home.glob(f"archived_sessions/*-{run_id}.jsonl"),
        }
    )
    if len(matches) != 1:
        sys.exit(
            f"transcript: expected one Codex transcript for {var_name}={run_id}, "
            f"found {len(matches)}"
        )
    return matches[0]


HARNESSES = ("antigravity", "claude-code", "codex")


def find(harness=None):
    ids = {}
    if os.environ.get(AGY_VAR):
        ids["antigravity"] = lambda: find_antigravity(os.environ[AGY_VAR])
    if os.environ.get(CLAUDE_VAR):
        ids["claude-code"] = lambda: find_claude(os.environ[CLAUDE_VAR])
    codex_var = next((var for var in CODEX_VARS if os.environ.get(var)), None)
    if codex_var:
        ids["codex"] = lambda: find_codex(os.environ[codex_var], codex_var)
    if harness:
        if harness not in ids:
            sys.exit(f"transcript: no {harness} id is set")
        return ids[harness]()
    if not ids:
        expected = ", ".join((CLAUDE_VAR, AGY_VAR, *CODEX_VARS))
        sys.exit(f"transcript: none of {expected} is set; cannot locate active run transcript")
    # A CLI started from another harness inherits the parent's id, so two ids are ambiguous.
    if len(ids) > 1:
        sys.exit(
            f"transcript: ids for {', '.join(ids)} are set; pass --harness with the one you run in"
        )
    return next(iter(ids.values()))()


def subagents(path):
    path = Path(path).resolve()
    # Claude Code layout: <project>/<session_id>/subagents/*.jsonl
    claude_dir = path.parent / path.stem / "subagents"
    if claude_dir.is_dir():
        return sorted(claude_dir.glob("*.jsonl"))

    # Antigravity layout: <app_data>/brain/<conv_id>/.system_generated/logs/transcript.jsonl
    if path.name == "transcript.jsonl" and path.parent.name == "logs":
        brain_dir = path.parents[3] if len(path.parents) > 3 else None
        if brain_dir and brain_dir.name == "brain":
            self_id = path.parents[2].name
            found = []
            seen = {self_id}
            for line in path.read_text(errors="ignore").splitlines():
                if "invoke_subagent" not in line and "conversationId" not in line:
                    continue
                for cid in UUID_RE.findall(line):
                    if cid in seen:
                        continue
                    cand = brain_dir / cid / ".system_generated" / "logs" / "transcript.jsonl"
                    if cand.is_file():
                        seen.add(cid)
                        found.append(cand)
            return sorted(found)

    # Codex layout: scan session_meta.parent_thread_id in the same Codex home
    if "sessions" in path.parts:
        parent_id = None
        with path.open(errors="ignore") as fh:
            for line in fh:
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if rec.get("type") == "session_meta":
                    parent_id = (rec.get("payload") or {}).get("id")
                    break
        if parent_id:
            idx = path.parts.index("sessions")
            sessions_root = Path(*path.parts[: idx + 1])
            found = []
            for cand in sorted(sessions_root.rglob("*.jsonl")):
                if cand.resolve() == path:
                    continue
                with cand.open(errors="ignore") as fh:
                    first = fh.readline()
                try:
                    rec = json.loads(first)
                except json.JSONDecodeError:
                    continue
                if (
                    rec.get("type") == "session_meta"
                    and (rec.get("payload") or {}).get("parent_thread_id") == parent_id
                ):
                    found.append(cand)
            return found

    return []


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(filter(None, (text_of(part) for part in content)))
    if isinstance(content, dict):
        for key in ("text", "content", "output"):
            if key in content:
                return text_of(content[key])
    return ""


def entries(record):
    kind = record.get("type")

    # Claude Code JSONL records
    if kind in ("user", "assistant"):
        prefix = "sidechain " if record.get("isSidechain") else ""
        content = (record.get("message") or {}).get("content")
        if isinstance(content, str):
            yield prefix + kind, content
            return
        for part in content or []:
            if not isinstance(part, dict):
                continue
            part_type = part.get("type")
            if part_type == "text":
                yield prefix + kind, part.get("text", "")
            elif part_type == "tool_use":
                yield prefix + "tool_use", f"{part.get('name')} {json.dumps(part.get('input'))}"
            elif part_type == "tool_result":
                yield prefix + "tool_result", text_of(part.get("content"))
        return

    # Antigravity JSONL records
    if kind == "USER_INPUT":
        yield "user", text_of(record.get("content"))
        return
    if kind == "PLANNER_RESPONSE":
        if record.get("content"):
            yield "assistant", text_of(record.get("content"))
        for call in record.get("tool_calls") or []:
            if isinstance(call, dict):
                name = call.get("name") or call.get("tool_name") or "tool"
                args = call.get("arguments") or call.get("args") or call.get("input") or ""
                if not isinstance(args, str):
                    args = json.dumps(args)
                yield "tool_use", f"{name} {args}"
        return
    if kind == "GENERIC":
        body = text_of(record.get("content")) or text_of(record.get("error"))
        if body:
            yield "tool_result", body
        return

    # Codex JSONL records
    if kind == "response_item":
        payload = record.get("payload") or {}
        ptype = payload.get("type")
        if ptype == "message":
            role = payload.get("role") or "assistant"
            if role in ("user", "assistant"):
                yield role, text_of(payload.get("content"))
        elif ptype in ("function_call", "custom_tool_call"):
            name = payload.get("name") or "tool"
            args = payload.get("arguments") or payload.get("input") or ""
            if not isinstance(args, str):
                args = json.dumps(args)
            yield "tool_use", f"{name} {args}"
        elif ptype in ("function_call_output", "custom_tool_call_output"):
            yield "tool_result", text_of(payload.get("output"))


def digest(path, start, width):
    with Path(path).open(errors="ignore") as lines:
        for number, line in enumerate(lines, 1):
            if number < start:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            for role, text in entries(record):
                flat = " ".join(text.split())
                if flat:
                    print(f"L{number} {role}: {flat[:width]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("path").add_argument("--harness", choices=HARNESSES)
    sub.add_parser("subagents").add_argument("file")
    digest_cmd = sub.add_parser("digest")
    digest_cmd.add_argument("file")
    digest_cmd.add_argument("--from", dest="start", type=int, default=1)
    digest_cmd.add_argument("--width", type=int, default=300)
    args = parser.parse_args()
    if args.command == "path":
        print(find(args.harness))
    elif args.command == "subagents":
        for child in subagents(args.file):
            print(child)
    else:
        digest(args.file, args.start, args.width)


if __name__ == "__main__":
    main()
