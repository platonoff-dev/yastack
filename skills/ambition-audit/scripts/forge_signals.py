#!/usr/bin/env python3
"""Forge signals (GitLab through glab, GitHub through gh) for an ambition audit.

Agents and orchestrators often work from GitLab or GitHub issues, so the verify
and decide walls show here:

  verify: MRs merged, minutes from open to merge, merges with no review note
          from you, merge bursts (5+ merges within an hour). Agents often push
          under your own account, so "not by you" undercounts agent work.
  decide: open issues by label, untriaged issues, issues waiting on a person
          (labels like human, discuss, blocked) and their age, and issues
          queued for an agent (labels like agent or bot, plus --queue-label).

Read-only: it sends only GET requests.

Usage: forge_signals.py [--sessions sessions.json] [--repo PATH ...] [--days 14]
                        [--queue-label LABEL ...] [--out PATH]
"""

import argparse
import json
import re
import statistics
import subprocess
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

# Keep the import from writing __pycache__ into the installed plugin.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_signals import resolve_repos  # noqa: E402

WAITING = re.compile(r"human|discuss|blocked|question|needs?-(input|decision)|waiting", re.I)
QUEUED = r"agent|\bbot\b|\bai\b|claude|codex|gemini|antigravity"


def run_json(*cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not r.stdout:
        return None
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        return None


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def remote_of(repo):
    r = subprocess.run(
        ["git", "-C", repo, "remote", "get-url", "origin"], capture_output=True, text=True
    )
    m = re.match(
        r"(?:https?://|ssh://)?(?:[^@/]+@)?([^/:]+)[:/](?:\d+/)?(.+?)(?:\.git)?/?$",
        r.stdout.strip(),
    )
    if not m:
        return None
    host, path = m[1], m[2]
    return ("github" if host == "github.com" else "gitlab"), host, path


def row(item_id, title, author, labels, created, updated, state=None):
    return {
        "id": item_id,
        "title": title,
        "author": author,
        "labels": labels,
        "created": created,
        "updated": updated,
        "state": state,
    }


def gitlab(host, path, since, me_cache):
    def api(endpoint):
        return run_json("glab", "api", "--hostname", host, endpoint)

    def pages(endpoint, cap=500):
        out, page = [], 1
        sep = "&" if "?" in endpoint else "?"
        while len(out) < cap:
            d = api(f"{endpoint}{sep}per_page=100&page={page}")
            if not d:
                break
            out += d
            if len(d) < 100:
                break
            page += 1
        return out

    pid = urllib.parse.quote(path, safe="")
    me = me_cache.setdefault(host, (api("user") or {}).get("username"))
    iso = since.strftime("%Y-%m-%dT%H:%M:%SZ")
    mrs = pages(f"projects/{pid}/merge_requests?updated_after={iso}&state=all")
    merged = [m for m in mrs if m.get("merged_at") and ts(m["merged_at"]) >= since]

    def my_notes(m):
        notes = api(f"projects/{pid}/merge_requests/{m['iid']}/notes?per_page=100") or []
        mine = [n for n in notes if not n.get("system") and n["author"]["username"] == me]
        return m["iid"], len(mine)

    with ThreadPoolExecutor(8) as ex:
        notes = dict(ex.map(my_notes, merged[:150]))
    merged_rows = [
        {
            "id": f"!{m['iid']}",
            "title": m["title"],
            "by_me": m["author"]["username"] == me,
            "created": m["created_at"],
            "merged": m["merged_at"],
            "my_notes": notes.get(m["iid"]),
        }
        for m in merged
    ]
    issue = lambda i: row(  # noqa: E731
        f"#{i['iid']}",
        i["title"],
        i["author"]["username"],
        i.get("labels", []),
        i["created_at"],
        i["updated_at"],
        i["state"],
    )
    open_mrs = [
        row(f"!{m['iid']}", m["title"], m["author"]["username"], [], m["created_at"], None)
        for m in mrs
        if m["state"] == "opened"
    ]
    open_issues = [issue(i) for i in pages(f"projects/{pid}/issues?state=opened")]
    new_issues = [issue(i) for i in pages(f"projects/{pid}/issues?created_after={iso}&state=all")]
    return me, merged_rows, open_mrs, open_issues, new_issues


def github(path, since, me_cache):
    def api(endpoint):
        return run_json("gh", "api", endpoint)

    me = me_cache.setdefault("github.com", (api("user") or {}).get("login"))
    iso = since.strftime("%Y-%m-%dT%H:%M:%SZ")
    pulls = api(f"repos/{path}/pulls?state=all&sort=updated&direction=desc&per_page=100") or []
    merged = [p for p in pulls if p.get("merged_at") and ts(p["merged_at"]) >= since]

    def my_notes(p):
        reviews = api(f"repos/{path}/pulls/{p['number']}/reviews") or []
        comments = api(f"repos/{path}/issues/{p['number']}/comments") or []
        mine = [x for x in reviews + comments if (x.get("user") or {}).get("login") == me]
        return p["number"], len(mine)

    with ThreadPoolExecutor(8) as ex:
        notes = dict(ex.map(my_notes, merged[:100]))
    merged_rows = [
        {
            "id": f"#{p['number']}",
            "title": p["title"],
            "by_me": p["user"]["login"] == me,
            "created": p["created_at"],
            "merged": p["merged_at"],
            "my_notes": notes.get(p["number"]),
        }
        for p in merged
    ]
    issue = lambda i: row(  # noqa: E731
        f"#{i['number']}",
        i["title"],
        i["user"]["login"],
        [label["name"] for label in i.get("labels", [])],
        i["created_at"],
        i["updated_at"],
        i["state"],
    )
    open_mrs = [
        row(f"#{p['number']}", p["title"], p["user"]["login"], [], p["created_at"], None)
        for p in pulls
        if p["state"] == "open"
    ]
    is_issue = lambda i: "pull_request" not in i  # noqa: E731
    open_issues = api(f"repos/{path}/issues?state=open&per_page=100") or []
    new_issues = api(f"repos/{path}/issues?state=all&since={iso}&per_page=100") or []
    return (
        me,
        merged_rows,
        open_mrs,
        [issue(i) for i in open_issues if is_issue(i)],
        [issue(i) for i in new_issues if is_issue(i) and ts(i["created_at"]) >= since],
    )


def peak_bursts(times):
    """Peak count of merges inside any one-hour window, per day, when it reaches 5."""
    peaks, i = {}, 0
    for j, t in enumerate(times):
        while t - times[i] > timedelta(hours=1):
            i += 1
        if j - i + 1 >= 5:
            day = times[i].strftime("%m-%d")
            peaks[day] = max(peaks.get(day, 0), j - i + 1)
    return peaks


def summarize(name, me, merged, open_mrs, open_issues, new_issues, now, queued_re):
    def minutes(m):
        return (ts(m["merged"]) - ts(m["created"])).total_seconds() / 60

    def age(i):
        return (now - ts(i["updated"])).days

    not_mine = [m for m in merged if not m["by_me"]]
    waiting = [i for i in open_issues if any(WAITING.search(lb) for lb in i["labels"])]
    queued = [i for i in open_issues if any(queued_re.search(lb) for lb in i["labels"])]
    return {
        "repo": name,
        "me": me,
        "merged": len(merged),
        "merged_not_by_me": len(not_mine),
        "minutes_to_merge_median": (
            round(statistics.median(minutes(m) for m in merged), 1) if merged else None
        ),
        "merged_within_10min": sum(minutes(m) < 10 for m in merged),
        "merged_without_my_note": sum(m["my_notes"] == 0 for m in merged),
        "not_mine_merged_without_my_note": sum(m["my_notes"] == 0 for m in not_mine),
        "merge_bursts": peak_bursts(sorted(ts(m["merged"]) for m in merged)),
        "open_mrs": [
            f"{m['id']} {m['title'][:60]} by {m['author']} ({(now - ts(m['created'])).days}d)"
            for m in open_mrs
        ][:10],
        "issues_created": len(new_issues),
        "issues_created_by_me": sum(i["author"] == me for i in new_issues),
        "issues_open": len(open_issues),
        "issues_untriaged": sum(not i["labels"] for i in open_issues),
        "issues_waiting_on_human": len(waiting),
        "issues_waiting_7d_plus": sorted(
            f"{i['id']} {i['title'][:60]} ({age(i)}d)" for i in waiting if age(i) >= 7
        )[:15],
        "issues_queued_for_agent": len(queued),
        "fastest_merges": [
            f"{m['id']} {m['title'][:60]} {minutes(m):.0f}min, your notes: {m['my_notes']}"
            for m in sorted(merged, key=minutes)[:5]
        ],
    }


def print_report(days, results, skipped):
    print(f"# Forge signals, last {days:g} days")
    for s in results:
        print(f"\n## {s['repo']} (you: {s['me']})")
        print(
            f"  merged={s['merged']} (not by you: {s['merged_not_by_me']})"
            f" | median open→merge {s['minutes_to_merge_median']} min"
            f" | merged <10 min: {s['merged_within_10min']}"
            f" | merged with no review note from you: {s['merged_without_my_note']}"
            f" (not authored by you: {s['not_mine_merged_without_my_note']})"
        )
        if s["merge_bursts"]:
            print(f"  merge bursts (peak merges within 1h, by day): {s['merge_bursts']}")
        print(
            f"  issues created={s['issues_created']} (by you {s['issues_created_by_me']})"
            f" | open={s['issues_open']} | untriaged={s['issues_untriaged']}"
            f" | waiting on a human={s['issues_waiting_on_human']}"
            f" | queued for an agent={s['issues_queued_for_agent']}"
        )
        for label, items in (
            ("waiting 7d+", s["issues_waiting_7d_plus"]),
            ("open MR", s["open_mrs"]),
            ("fastest merge", s["fastest_merges"]),
        ):
            for x in items:
                print(f"  {label}: {x}")
    for x in skipped:
        print(f"skipped {x}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sessions", help="JSON written by extract_sessions.py --out")
    ap.add_argument("--repo", action="append", default=[])
    ap.add_argument("--days", type=float, default=14)
    ap.add_argument(
        "--queue-label", action="append", default=[], help="label that queues an issue for agents"
    )
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    now = datetime.now(UTC)
    since = now - timedelta(days=a.days)
    queued_re = re.compile("|".join([QUEUED, *map(re.escape, a.queue_label)]), re.I)

    roots, _ = resolve_repos(a.sessions, a.repo)
    me_cache, results, skipped = {}, [], []
    for r in roots:
        remote = remote_of(r)
        if not remote:
            skipped.append(f"{r}: no origin remote")
            continue
        kind, host, path = remote
        if kind == "github":
            data = github(path, since, me_cache)
        else:
            data = gitlab(host, path, since, me_cache)
        if data[0] is None:
            skipped.append(f"{host}/{path}: forge CLI missing or not signed in")
            continue
        results.append(summarize(f"{host}/{path}", *data, now, queued_re))

    if a.out:
        out = {"window_days": a.days, "repos": results, "skipped": skipped}
        a.out.write_text(json.dumps(out, indent=1))
    print_report(a.days, results, skipped)


if __name__ == "__main__":
    sys.exit(main())
