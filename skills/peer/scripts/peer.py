#!/usr/bin/env python3
"""Run a brief on a model from another vendor through that vendor's CLI. See ../SKILL.md."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import tomllib
from datetime import UTC, datetime
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
REGISTRY = SKILL / "providers.toml"
LOCAL = Path(os.environ.get("YASTACK_PEERS", Path.home() / ".config" / "yastack" / "peers.toml"))
NO_PEER = 3
DIRTY_FAILURE = 4
PLACEHOLDER = re.compile(r"\{(\w+)\}")
TRANSCRIPTS = "MUX_HELPER_TRANSCRIPTS"


class Unavailable(Exception):
    pass


def log(msg):
    print(f"peer: {msg}", file=sys.stderr)


def detect_host_vendor(override=None):
    """Identify the vendor hosting this session so peer.py skips it."""
    if override is not None:
        return override.strip().lower()
    env_override = os.environ.get("YASTACK_HOST_VENDOR")
    if env_override is not None:
        return env_override.strip().lower()
    if (
        os.environ.get("ANTIGRAVITY_AGENT")
        or os.environ.get("ANTIGRAVITY_CONVERSATION_ID")
        or os.environ.get("GEMINI_CLI")
    ):
        return "google"
    if (
        os.environ.get("CODEX_THREAD_ID")
        or os.environ.get("CODEX_SESSION_ID")
        or os.environ.get("CODEX_SANDBOX")
        or os.environ.get("CODEX_CI")
    ):
        return "openai"
    if (
        os.environ.get("CLAUDECODE")
        or os.environ.get("CLAUDE_CODE_SESSION_ID")
        or os.environ.get("CLAUDE_CODE_ENTRYPOINT")
    ):
        return "anthropic"
    return ""


def load():
    registry = tomllib.loads(REGISTRY.read_text())
    local = tomllib.loads(LOCAL.read_text()) if LOCAL.is_file() else {}
    providers = registry["provider"]
    for name, override in local.items():
        if isinstance(override, dict):
            if name not in providers:
                sys.exit(f"peer: {LOCAL} configures unknown provider {name!r}")
            providers[name] = providers[name] | override
    return local.get("order", registry["order"]), providers


def git(cwd, *args, **kw):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, check=True, **kw)


def git_state(cwd):
    status = git(cwd, "status", "--porcelain=v1", "-uall").stdout
    return status + git(cwd, "diff", "HEAD", "--binary").stdout


def make_worktree(source, path):
    """Detached worktree at HEAD with the source's uncommitted and untracked files carried over."""
    if path.exists():
        sys.exit(f"peer: {path} already exists; pass a new path to --worktree")
    root = Path(git(source, "rev-parse", "--show-toplevel", text=True).stdout.strip())
    git(root, "worktree", "add", "--detach", str(path), "HEAD")
    patch = git(root, "diff", "HEAD", "--binary").stdout
    if patch:
        subprocess.run(["git", "-C", str(path), "apply", "--binary"], input=patch, check=True)
    untracked = git(root, "ls-files", "--others", "--exclude-standard", "-z", text=True).stdout
    for rel in filter(None, untracked.split("\0")):
        (path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / rel, path / rel)
    return path


def is_linked_worktree(cwd):
    try:
        dirs = git(cwd, "rev-parse", "--absolute-git-dir", "--git-common-dir", text=True).stdout
    except subprocess.CalledProcessError:
        return False
    git_dir, common = dirs.split()
    return Path(git_dir).resolve() != (Path(cwd) / common).resolve()


def check(provider, host_vendor):
    if host_vendor and provider["vendor"] == host_vendor:
        raise Unavailable(f"vendor {host_vendor} is the parent's own")
    if not shutil.which(provider["bin"]):
        raise Unavailable(f"{provider['bin']} not on PATH")
    detect = provider.get("detect")
    if detect and subprocess.run(detect, capture_output=True, timeout=30).returncode:
        raise Unavailable(f"`{' '.join(detect)}` failed; not logged in")


def argv(provider, mode, values, transcript):
    parts = list(provider["review"]) if mode == "review" else provider["base"] + provider[mode]
    if provider.get("model"):
        parts += provider["model_args"]
    if provider.get("effort") and "effort_args" in provider:
        parts += provider["effort_args"]
    if transcript:
        # A local `review` override may already carry the flag; Codex rejects it twice.
        parts += [arg for arg in provider["transcript_args"] if arg not in parts]
    if mode != "review":
        parts += provider["prompt_args"]
    return [PLACEHOLDER.sub(lambda m: values[m[1]], part) for part in parts]


def failure(run, stream):
    if stream:
        for line in reversed(stream.read_text().splitlines()):
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if not isinstance(event, dict):
                continue
            if event.get("type") == "turn.failed" and isinstance(event.get("error"), dict):
                return str(event["error"].get("message"))[:300]
            if event.get("type") == "error":
                return str(event.get("message"))[:300]
    for text in (run.stderr, run.stdout or ""):
        lines = [line for line in text.splitlines() if line.strip()]
        if lines:
            return lines[-1].strip()[:300]
    return "no output"


def now():
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


class Transcript:
    """A run's event stream and sidecar, `<name>.jsonl` and `<name>.json`, for the orchestrator."""

    def __init__(self, directory, name, provider, mode):
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        base = Path(directory) / f"{mode}-{stamp}-{os.getpid()}-{name}"
        self.sidecar = base.with_suffix(".json")
        self.stream = base.with_suffix(".jsonl")
        self.file = self.stream.open("w")
        self.fields = {
            "provider": name,
            "model": provider.get("model", ""),
            "mode": mode,
            "started_at": now(),
        }
        self.write()

    def write(self):
        self.sidecar.write_text(json.dumps(self.fields) + "\n")

    def end(self, model):
        self.file.close()
        self.fields["model"] = model or self.fields["model"]
        self.fields["ended_at"] = now()
        try:
            self.write()
        except OSError as e:
            log(f"transcript {self.sidecar}: {e}")


def open_transcript(provider, name, mode):
    """Record the run where $MUX_HELPER_TRANSCRIPTS says; a failure here never fails the peer."""
    directory = os.environ.get(TRANSCRIPTS)
    if not directory or "transcript_args" not in provider:
        return None
    try:
        return Transcript(directory, name, provider, mode)
    except OSError as e:
        log(f"no transcript in {directory}: {e}")
        return None


def parse_stdout_json(raw):
    """Extract (final_text, model) from Claude or Antigravity JSON print output."""
    text = (raw or "").strip()
    if not text:
        raise Unavailable("empty JSON stdout")
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise Unavailable(f"invalid JSON stdout: {exc}") from None
    if not isinstance(payload, dict):
        raise Unavailable("unexpected JSON payload")
    if payload.get("is_error") or payload.get("status") not in (None, "SUCCESS"):
        err = payload.get("error") or payload.get("result") or payload.get("status")
        raise Unavailable(f"provider error: {str(err)[:300]}")
    final = payload.get("result")
    if final is None:
        final = payload.get("response")
    if not isinstance(final, str) or not final.strip():
        raise Unavailable("finished without a final message")
    model = payload.get("model")
    if not model and isinstance(payload.get("modelUsage"), dict) and payload["modelUsage"]:
        model = max(
            payload["modelUsage"].items(),
            key=lambda kv: kv[1].get("costUSD", 0) if isinstance(kv[1], dict) else 0,
        )[0]
    return final, model


def attempt(provider, name, mode, cwd, prompt, out, timeout, base_ref):
    values = {
        "prompt": prompt,
        "base_ref": base_ref,
        "out": str(out),
        "model": provider.get("model", ""),
        "effort": provider.get("effort", ""),
    }
    output_mode = provider.get("output_mode", "file")
    transcript = open_transcript(provider, name, mode) if output_mode == "file" else None
    model = None
    try:
        try:
            run = subprocess.run(
                argv(provider, mode, values, transcript),
                cwd=cwd,
                stdin=subprocess.DEVNULL,
                stdout=transcript.file if transcript else subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            raise Unavailable(f"timed out after {int(timeout)}s") from None
        if run.returncode:
            stream = transcript.stream if transcript else None
            raise Unavailable(f"exit {run.returncode}: {failure(run, stream)}")

        if output_mode == "stdout-json":
            final, json_model = parse_stdout_json(run.stdout)
            out.write_text(final if final.endswith("\n") else final + "\n")
            model = json_model or provider.get("model")
        else:
            if not out.is_file() or not out.read_text().strip():
                raise Unavailable("finished without a final message")
            pattern = provider.get("model_pattern")
            match = re.search(pattern, run.stderr) if pattern else None
            model = match[1] if match else provider.get("model")
        return model or "default"
    finally:
        if transcript:
            transcript.end(model)


def cmd_list(args):
    order, providers = load()
    host_vendor = detect_host_vendor(args.host_vendor)
    for name in order:
        provider = providers[name]
        try:
            check(provider, host_vendor)
            status = "ready" if provider.get("detect") else "installed; login not checked"
        except Unavailable as why:
            status = f"unavailable: {why}"
        model = provider.get("model") or "cli default"
        print(f"{name}\tvendor={provider['vendor']}\tmodel={model}\t{status}")
    for name in sorted(set(providers) - set(order)):
        print(f"{name}\tvendor={providers[name]['vendor']}\tnot in order")


def cmd_run(args):
    order, providers = load()
    host_vendor = detect_host_vendor(args.host_vendor)
    if args.provider:
        if args.provider not in providers:
            sys.exit(f"peer: unknown provider {args.provider!r}")
        order = [args.provider]
    cwd = Path(args.cwd).resolve()
    if args.worktree:
        cwd = make_worktree(cwd, Path(args.worktree).resolve())
        log(f"worktree {cwd}")
    if args.mode == "write" and not is_linked_worktree(cwd):
        sys.exit(f"peer: write mode needs its own worktree; {cwd} is not one. Pass --worktree.")
    if args.base:
        try:
            git(cwd, "merge-base", "HEAD", args.base, text=True)
        except subprocess.CalledProcessError as e:
            sys.exit(f"peer: --base {args.base!r} has no merge base with HEAD: {e.stderr.strip()}")
    prompt = Path(args.prompt_file).read_text() if args.prompt_file else ""
    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + args.timeout

    for name in order:
        provider = providers[name]
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            log(f"skip {name}: --timeout {args.timeout}s used up")
            continue
        before = git_state(cwd) if args.mode == "write" else None
        out.unlink(missing_ok=True)
        try:
            if args.mode == "review" and "review" not in provider:
                raise Unavailable("no review command")
            check(provider, host_vendor)
            model = attempt(provider, name, args.mode, cwd, prompt, out, remaining, args.base)
        except Unavailable as why:
            log(f"skip {name}: {why}")
            if before is not None and git_state(cwd) != before:
                log(f"{name} failed after editing {cwd}; not running another peer on its edits")
                return DIRTY_FAILURE
            continue
        print(f"peer provider={name} vendor={provider['vendor']} model={model} cwd={cwd} out={out}")
        return 0
    log("no peer could run")
    return NO_PEER


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    list_cmd = sub.add_parser("list", help="show each provider and whether it can run")
    list_cmd.add_argument("--host-vendor", help="override detected host vendor to skip")
    list_cmd.set_defaults(func=cmd_list)
    run = sub.add_parser("run", help="run one brief on the first peer that can")
    run.add_argument("--mode", choices=["read-only", "write"], required=True)
    run.add_argument("--prompt-file", required=True)
    run.add_argument("--worktree", help="create this worktree from --cwd's repo and work there")
    run.set_defaults(base="")
    review = sub.add_parser("review", help="run the peer CLI's own read-only code review")
    review.add_argument("--base", required=True, help="branch the reviewed commits merge into")
    review.set_defaults(mode="review", prompt_file=None, worktree=None)
    for cmd in (run, review):
        cmd.add_argument("--out", required=True, help="file that receives the peer's final message")
        cmd.add_argument("--cwd", default=".", help="directory the peer works in")
        cmd.add_argument("--provider", help="run only this provider")
        cmd.add_argument("--host-vendor", help="override detected host vendor to skip")
        cmd.add_argument("--timeout", type=int, default=1500, help="seconds across all attempts")
        cmd.set_defaults(func=cmd_run)
    args = parser.parse_args()
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
