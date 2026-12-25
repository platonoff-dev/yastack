"""How run.py starts each harness headless, and how run.py and grade.py read its transcript.

Codex and Antigravity get a home of their own per run, made from a template that has only the
login and the stack variant installed, so the user's own config, plugins, and hooks stay out.
"""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

MODELS = {"claude": "opus", "codex": "gpt-6.3-astra", "agy": "gemini-4-neon-high"}
# How a user invokes the entry skill in each CLI. Antigravity's print mode expands only the
# plugin-namespaced command; a bare /ship reaches the model as plain text.
ENTRY = {"claude": "/{} ", "codex": "${} ", "agy": "/yastack:{} "}
SKILL_MD = re.compile(r"skills/(?:\{([\w,-]+)\}|([\w-]+))/SKILL\.md")


def skills_in(text):
    """Skill names whose SKILL.md a command or path reads, brace lists included."""
    return {n for a, b in SKILL_MD.findall(text) for n in (a.split(",") if a else [b])}


def entry_skill(plugin):
    """The entry skill's name. Revisions before the rename call it yastack."""
    return "ship" if (Path(plugin) / "skills/ship").is_dir() else "yastack"


def template(harness, name, plugin, root):
    """A home with the login and this variant installed, made once per iteration."""
    if harness == "claude":
        return None
    dest = root.parent / "homes" / root.name / f"{harness}-{name}"
    if (dest / ".ready").exists():
        return dest
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    real = Path.home()
    env = {"PATH": os.environ["PATH"], "LANG": "C.UTF-8"}
    if harness == "codex":
        shutil.copy(real / ".codex/auth.json", dest / "auth.json")
        env |= {"HOME": str(real), "CODEX_HOME": str(dest)}
        for cmd in (["marketplace", "add", str(plugin)], ["add", "yastack@yastack"]):
            subprocess.run(["codex", "plugin", *cmd], env=env, check=True, capture_output=True)
    else:
        app = dest / ".gemini/antigravity-cli"
        app.mkdir(parents=True)
        for f in ("antigravity-oauth-token", "installation_id"):
            shutil.copy(real / ".gemini/antigravity-cli" / f, app / f)
        (app / "settings.json").write_text(json.dumps({"trustedWorkspaces": [str(root.parent)]}))
        env |= {"HOME": str(dest)}
        subprocess.run(
            ["agy", "plugin", "install", str(plugin)],
            env=env,
            check=True,
            capture_output=True,
            cwd=dest,
        )
    (dest / ".ready").touch()
    return dest


def command(harness, plugin, home, rundir, sandbox, prompt, budget):
    """argv and the env entries beyond HOME/PATH/USER/LANG/TERM for one run."""
    model, text = MODELS[harness], ENTRY[harness].format(entry_skill(plugin)) + prompt
    if harness == "claude":
        return [
            "claude",
            "-p",
            "--model",
            model,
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
            text,
        ], {}
    own = rundir / "home"
    shutil.copytree(home, own, symlinks=True)
    if harness == "codex":
        # --approve-for-me is Codex's counterpart of Claude's auto mode: the workspace-write
        # sandbox, with approval requests (a write to .git, say) sent to an automatic reviewer.
        return [
            "codex",
            "exec",
            "--ephemeral",
            "--color",
            "never",
            "-m",
            model,
            "-c",
            'model_reasoning_effort="high"',
            "--approve-for-me",
            "--add-dir",
            str(sandbox),
            "-o",
            str(rundir / "last-message.md"),
            "--json",
            text,
        ], {"CODEX_HOME": str(own)}
    return [
        "agy",
        "--output-format",
        "stream-json",
        "--mode",
        "auto",
        "--dangerously-skip-permissions",
        "--model",
        model,
        "-p",
        text,
    ], {"HOME": str(own)}


def events(rundir):
    path = rundir / "transcript.jsonl"
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text().splitlines() if x.startswith("{")]


def digest(harness, rundir):
    """The final reply, shell commands, tool counts, skills read, and usage of one run."""
    evs = events(rundir)
    d = {"final": "", "commands": [], "tools": {}, "skills": set(), "usage": {}}

    def tool(name):
        d["tools"][name] = d["tools"].get(name, 0) + 1

    if harness == "claude":
        for e in evs:
            if e.get("type") != "assistant":
                continue
            for b in e.get("message", {}).get("content", []):
                if b.get("type") != "tool_use":
                    continue
                tool(b["name"])
                inp = b.get("input", {})
                if b["name"] == "Skill":
                    d["skills"].add(inp.get("skill", "").split(":")[-1])
                if "command" in inp:
                    d["commands"].append(inp["command"])
        res = next((e for e in reversed(evs) if e.get("type") == "result"), None) or {}
        u = res.get("usage") or {}
        d["final"] = str(res.get("result") or "")
        d["usage"] = {
            "total_tokens": sum(
                u.get(k, 0) or 0
                for k in (
                    "input_tokens",
                    "output_tokens",
                    "cache_read_input_tokens",
                    "cache_creation_input_tokens",
                )
            ),
            "output_tokens": u.get("output_tokens"),
            "duration_ms": res.get("duration_ms"),
            "cost_usd": res.get("total_cost_usd"),
            "num_turns": res.get("num_turns"),
            "result_subtype": res.get("subtype"),
        }
    elif harness == "codex":
        last, usage, turns = "", {}, 0
        for e in evs:
            it = e.get("item") or {}
            if e.get("type") == "turn.completed":
                turns += 1
                for k, v in (e.get("usage") or {}).items():
                    usage[k] = usage.get(k, 0) + (v or 0)
            if e.get("type") != "item.completed":
                continue
            kind = it.get("type")
            if kind == "agent_message":
                last = it.get("text", "")
            elif kind == "command_execution":
                tool("shell")
                d["commands"].append(it.get("command", ""))
                d["skills"].update(skills_in(it.get("command", "")))
            elif kind and kind != "tool_call":
                tool(kind)
        out = rundir / "last-message.md"
        d["final"] = out.read_text() if out.exists() else last
        d["usage"] = {
            "total_tokens": usage.get("input_tokens", 0) + usage.get("output_tokens", 0),
            "output_tokens": usage.get("output_tokens"),
            "num_turns": turns,
        }
    else:
        res = {}
        for e in evs:
            if e.get("event") == "result":
                res = e.get("result") or {}
            su = e.get("step_update") or {}
            if su.get("state") != "DONE" or su.get("step_type") != "tool":
                continue
            name = su.get("tool_name", "")
            tool(name)
            params = (su.get("tool_info") or {}).get("parameters") or {}
            if name == "run_command":
                d["commands"].append(params.get("CommandLine", ""))
            d["skills"].update(skills_in(json.dumps(params)))
        u = res.get("usage") or {}
        d["final"] = str(res.get("response") or "")
        d["usage"] = {
            "total_tokens": sum(
                u.get(k, 0) or 0 for k in ("input_tokens", "cache_read_tokens", "output_tokens")
            ),
            "output_tokens": u.get("output_tokens"),
            "duration_ms": int((res.get("duration_seconds") or 0) * 1000) or None,
            "num_turns": res.get("num_turns"),
            "result_subtype": res.get("status"),
        }
    d["skills"] = sorted(d["skills"] - {""})
    return d
