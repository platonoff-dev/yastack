#!/usr/bin/env python3
"""Git signals for an ambition audit: how much shipped, and how much was redone.

Finds the repos behind the sessions that extract_sessions.py found (worktrees fold
into their main repo) plus any --repo. For each repo, over the window, it splits
commits by author (you, your agents, colleagues) and reports on yours and your
agents' commits:

  revert_rate = reverts / commits                 (the article's "slop meter")
  rework_rate = (reverts + fix-ups) / commits     (a broader version of it)
  fix_share   = share of commits titled "fix..."  (bug fixing versus building)
  hotspots    = files touched by 4+ commits

Reverts and fix-ups count only when the subject says so. Many people fix recent
work in commits that don't, so a zero means "no labelled rework". Read hotspots
for the rest. Agent commits are recognized by author identity (t3code, a bot,
claude) or a Co-Authored-By trailer. Pass --agent-pattern for other agent
identities. Agents that commit as you count as you. Pass --author for an address
your git config doesn't know.

Usage: git_signals.py [--sessions sessions.json] [--repo PATH ...] [--days 14]
                      [--author EMAIL ...] [--agent-pattern REGEX] [--out PATH]
"""

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

HOME = str(Path.home())
FIXUP = re.compile(
    r"^(fixup!|squash!|amend!)"
    r"|^(fix|hotfix)(\(.*?\))?[:!]?\s.*\b(previous|last|regression|broken|again|typo)\b",
    re.I,
)
REVERT = re.compile(r'^Revert "|^revert[:( ]|\brevert(s|ed)? (commit|change|MR|PR|!\d+)', re.I)
FIX = re.compile(r"(fix|hotfix)\b|fix(es|ed)?\s", re.I)
TRAILER = re.compile(
    r"Co-Authored-By:.*(Claude|noreply@anthropic\.com|openai|codex|gemini|antigravity|\[bot\])"
    r"|Generated with \[Claude",
    re.I,
)
AGENT_ID = (
    r"t3code|\bbot\b|_bot_|\[bot\]|bot@|noreply@anthropic|claude|openai|codex|gemini|antigravity"
)


def git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def repo_root(path):
    if not Path(path).is_dir():
        return None
    common = git(path, "rev-parse", "--path-format=absolute", "--git-common-dir").strip()
    if not common:
        return None
    p = Path(common)
    return str(p.parent) if p.name == ".git" else common


def guess_from_t3(cwd):
    """A deleted T3 worktree ~/.t3/worktrees/<name>/... maps to a clone named <name>."""
    m = re.search(r"/\.t3/worktrees/([^/]+)/", cwd or "")
    if not m:
        return None
    home = Path.home()
    for pattern in (f"dev/{m[1]}", f"dev/*/{m[1]}", f"dev/*/*/{m[1]}", f".t3/projects/{m[1]}"):
        for hit in home.glob(pattern):
            r = repo_root(hit)
            if r:
                return r
    return None


def resolve_repos(sessions_file, extra):
    cwds = []
    if sessions_file:
        cwds = json.loads(Path(sessions_file).read_text())["summary"].get("cwds", [])
    roots, unresolved = [], []
    for c in cwds + extra:
        r = repo_root(c) or guess_from_t3(c)
        if r and r not in roots:
            roots.append(r)
        elif not r and "/scratch" not in c:
            unresolved.append(c)
    return sorted(roots), sorted(set(unresolved))


def my_identity(repos, extra):
    """Emails and names you commit under: global and per-repo config, plus --author."""
    emails, names = {e.lower() for e in extra}, set()
    for r in [*repos, HOME]:
        emails |= {e.lower() for e in git(r, "config", "--get-all", "user.email").split()}
        names |= {n.strip().lower() for n in git(r, "config", "--get-all", "user.name").split("\n")}
    return emails - {""}, names - {""}


def who(email, name, me, agent_id):
    if agent_id.search(email) or agent_id.search(name):
        return "agent"
    if email in me[0] or name in me[1]:
        return "me"
    return "other"


def analyze(repo, days, me, agent_id):
    log = git(
        repo,
        "log",
        "--all",
        "--no-merges",
        f"--since={days}.days",
        "--format=%x1e%H%x1f%ae%x1f%an%x1f%ad%x1f%s%x1f%b%x1d",
        "--date=short",
        "--name-only",
    )
    commits, seen, by, colleagues = [], set(), Counter(), Counter()
    for chunk in log.split("\x1e")[1:]:
        head, _, files = chunk.partition("\x1d")
        parts = head.split("\x1f")
        if len(parts) < 6 or parts[0] in seen:
            continue
        h, email, name, date, subject, body = parts[:6]
        seen.add(h)
        kind = who(email.lower(), name.lower(), me, agent_id)
        by[kind] += 1
        if kind == "other":
            colleagues[name or email] += 1
            continue
        commits.append(
            {
                "date": date,
                "subject": subject,
                "agent": kind == "agent" or bool(TRAILER.search(body)),
                "files": [f for f in files.split("\n") if f.strip()],
            }
        )
    n = len(commits)
    reverts = [c["subject"] for c in commits if REVERT.search(c["subject"])]
    fixups = [c["subject"] for c in commits if FIXUP.search(c["subject"])]
    fixes = sum(bool(FIX.match(c["subject"])) for c in commits)
    touched = Counter(f for c in commits for f in set(c["files"]))
    rate = lambda k: round(k / n, 3) if n else None  # noqa: E731
    return {
        "repo": repo,
        "commits": n,
        "by_me": by["me"],
        "by_agents": sum(c["agent"] for c in commits),
        "by_colleagues": by["other"],
        "colleagues": colleagues.most_common(4),
        "reverts": len(reverts),
        "fixups": len(fixups),
        "fix_commits": fixes,
        "fix_share": rate(fixes),
        "revert_rate": rate(len(reverts)),
        "rework_rate": rate(len(reverts) + len(fixups)),
        "active_days": len({c["date"] for c in commits}),
        "hotspots": [(f, k) for f, k in touched.most_common(8) if k >= 4],
        "revert_subjects": reverts[:10],
        "fixup_subjects": fixups[:10],
        "sample_subjects": [c["subject"] for c in commits][:25],
    }


def print_report(days, me, results, unresolved):
    tot = sum(r["commits"] for r in results)
    rv = sum(r["reverts"] for r in results)
    fx = sum(r["fixups"] for r in results)
    print(f"# Git signals, last {days:g} days: you and your agents (colleagues excluded)")
    print(f"you commit as: {', '.join(sorted(me[0] | me[1]))}")
    line = (
        f"total commits: {tot} | by you: {sum(r['by_me'] for r in results)}"
        f" | agent-made (author or co-author): {sum(r['by_agents'] for r in results)}"
        f" | reverts: {rv}"
        f" | fix-ups: {fx} | fix-titled: {sum(r['fix_commits'] for r in results)}"
    )
    if tot:
        line += f" | revert rate: {rv / tot:.1%} | rework rate: {(rv + fx) / tot:.1%}"
    print(line)
    for r in results:
        print(f"\n## {r['repo'].replace(HOME, '~')}")
        if not r["commits"]:
            print("  no commits by you or your agents in the window")
            continue
        print(
            f"  commits={r['commits']} you={r['by_me']} agent-made={r['by_agents']}"
            f" colleagues={r['by_colleagues']} reverts={r['reverts']} fixups={r['fixups']}"
            f" fix_share={r['fix_share']} active_days={r['active_days']}"
        )
        if r["hotspots"]:
            spots = ", ".join(f"{f}×{k}" for f, k in r["hotspots"])
            print(f"  hotspots (files touched by 4+ commits): {spots}")
        for s in r["revert_subjects"]:
            print(f"  revert: {s}")
        for s in r["fixup_subjects"]:
            print(f"  fixup:  {s}")
        if r["colleagues"]:
            print("  colleagues (excluded): " + ", ".join(f"{e}×{k}" for e, k in r["colleagues"]))
        print("  recent subjects: " + " | ".join(r["sample_subjects"][:12]))
    if unresolved:
        print("\nNot analyzed (path gone or remote host): " + ", ".join(unresolved[:15]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sessions", help="JSON written by extract_sessions.py --out")
    ap.add_argument("--repo", action="append", default=[])
    ap.add_argument("--days", type=float, default=14)
    ap.add_argument("--author", action="append", default=[], help="another email you commit as")
    ap.add_argument("--agent-pattern", help="regex for more agent author names or emails")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()

    roots, unresolved = resolve_repos(a.sessions, a.repo)
    agent_id = re.compile(AGENT_ID + (f"|{a.agent_pattern}" if a.agent_pattern else ""), re.I)
    me = my_identity(roots, a.author)
    days = f"{a.days:g}"
    results = sorted(
        (analyze(r, days, me, agent_id) for r in roots), key=lambda r: not r["commits"]
    )
    if a.out:
        out = {"window_days": a.days, "repos": results, "unresolved_cwds": unresolved}
        a.out.write_text(json.dumps(out, indent=1))
    print_report(a.days, me, results, unresolved)


if __name__ == "__main__":
    sys.exit(main())
