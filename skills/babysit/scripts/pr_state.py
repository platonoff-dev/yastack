#!/usr/bin/env python3
"""Print whether a PR or MR is merge-ready, and what blocks it. See ../SKILL.md.

Exit 0 when merge-ready (what is left waits on a person), 1 when something blocks it that you can
fix, 2 while checks are pending, 3 on an error. --wait blocks until no check is pending.
"""

import argparse
import json
import re
import subprocess
import sys
import time

READY, BLOCKED, PENDING, ERROR = 0, 1, 2, 3

THREADS = """
query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) {
    pullRequest(number: $number) {
      reviewThreads(first: 100) {
        nodes {
          isResolved isOutdated path line
          comments(first: 50) { nodes { author { login } body createdAt url } }
        }
      }
    }
  }
}"""


class Failed(Exception):
    pass


def run(cmd, ok_codes=(0,)):
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode not in ok_codes:
        raise Failed(f"{' '.join(cmd[:3])}: {(proc.stderr or proc.stdout).strip()}")
    return proc.stdout


def forge():
    url = run(["git", "remote", "get-url", "origin"]).strip()
    if "github" in url:
        return "github"
    if "gitlab" in url:
        return "gitlab"
    # Self-hosted: whichever CLI recognizes the remote.
    for name, probe in (("github", ["gh", "repo", "view"]), ("gitlab", ["glab", "repo", "view"])):
        try:
            run(probe)
            return name
        except (Failed, FileNotFoundError):
            pass
    raise Failed(f"cannot tell the forge of {url}; neither gh nor glab recognizes it")


def short(text, n=300):
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 3] + "..."


def github(pr):
    fields = (
        "number,url,state,isDraft,headRefName,headRefOid,baseRefName,mergeable,"
        "reviewDecision,author,reviews,comments,commits"
    )
    view = json.loads(run(["gh", "pr", "view", *pr, "--json", fields]))
    me = view["author"]["login"]
    owner, name = re.search(r"github\.com/([^/]+)/([^/]+)/pull/", view["url"]).groups()

    # gh exits 8 while checks are pending and 1 when one failed; the JSON is on stdout either way.
    out = run(
        ["gh", "pr", "checks", str(view["number"]), "--json", "name,bucket,link,workflow"],
        ok_codes=(0, 1, 8),
    )
    checks = []
    for c in json.loads(out or "[]"):
        state = {"pass": "pass", "skipping": "pass", "pending": "pending"}.get(c["bucket"], "fail")
        checks.append((state, c["name"], c.get("link") or ""))

    data = json.loads(
        run(
            [
                "gh",
                "api",
                "graphql",
                "-f",
                f"query={THREADS}",
                "-F",
                f"owner={owner}",
                "-F",
                f"name={name}",
                "-F",
                f"number={view['number']}",
            ]
        )
    )
    threads = []
    for t in data["data"]["repository"]["pullRequest"]["reviewThreads"]["nodes"]:
        notes = t["comments"]["nodes"]
        if t["isResolved"] or not notes:
            continue
        first, last = notes[0], notes[-1]
        where = f"{t['path']}:{t['line'] or '?'}" + (" (outdated)" if t["isOutdated"] else "")
        answered = last["author"]["login"] == me
        threads.append((answered, where, first["author"]["login"], first["body"], first["url"]))

    last_mine = max(
        [c["createdAt"] for c in view["comments"] if c["author"]["login"] == me], default=""
    )
    comments = [
        (c["author"]["login"], c["body"])
        for c in view["comments"]
        if c["author"]["login"] != me and c["createdAt"] > last_mine
    ]
    # Review summaries are shown but do not block: their requests live in threads, or in the
    # review decision.
    reviews = [
        (f"{r['author']['login']} ({r['state'].lower()})", r["body"])
        for r in view["reviews"]
        if r["author"]["login"] != me and r["body"].strip()
    ]

    head_time = view["commits"][-1]["committedDate"] if view["commits"] else ""
    changes = [
        r
        for r in view["reviews"]
        if r["state"] == "CHANGES_REQUESTED" and r["author"]["login"] != me
    ]
    decision = view["reviewDecision"] or "none"
    # A request older than the last push, with every thread answered, waits on the reviewer.
    stale = bool(changes) and max(r["submittedAt"] for r in changes) < head_time
    return dict(
        title=f"PR #{view['number']} {view['url']}",
        head=view["headRefOid"][:12],
        branches=f"{view['headRefName']} -> {view['baseRefName']}",
        state=view["state"].lower(),
        draft=view["isDraft"],
        conflicts={"CONFLICTING": "yes", "MERGEABLE": "no"}.get(view["mergeable"], "unknown"),
        checks=checks,
        threads=threads,
        comments=comments,
        reviews=reviews,
        decision=decision.lower(),
        changes_requested=decision == "CHANGES_REQUESTED" and not stale,
        needs_approval=decision in ("REVIEW_REQUIRED", "CHANGES_REQUESTED"),
    )


def gitlab(mr):
    view = json.loads(run(["glab", "mr", "view", *mr, "--output", "json"]))
    me = view["author"]["username"]
    iid = view["iid"]
    checks = []
    pipeline = view.get("head_pipeline") or {}
    if pipeline:
        jobs = json.loads(run(["glab", "api", f"projects/:id/pipelines/{pipeline['id']}/jobs"]))
        for j in jobs:
            s = j["status"]
            if s in ("success", "skipped", "manual") or (s == "failed" and j.get("allow_failure")):
                state = "pass"
            elif s in ("failed", "canceled"):
                state = "fail"
            else:
                state = "pending"
            checks.append((state, j["name"], f"job {j['id']} {j.get('web_url', '')}".strip()))
    elif view.get("sha"):
        checks.append(("pending", "pipeline", "no pipeline for the head yet"))

    discussions = json.loads(run(["glab", "api", f"projects/:id/merge_requests/{iid}/discussions"]))
    threads, comments = [], []
    for d in discussions:
        notes = [n for n in d["notes"] if not n.get("system")]
        if not notes:
            continue
        first, last = notes[0], notes[-1]
        if first.get("resolvable"):
            if first.get("resolved"):
                continue
            pos = first.get("position") or {}
            where = f"{pos.get('new_path', '?')}:{pos.get('new_line') or '?'}"
            answered = last["author"]["username"] == me
            threads.append((answered, where, first["author"]["username"], first["body"], d["id"]))
        elif last["author"]["username"] != me:
            comments.append((last["author"]["username"], last["body"]))

    status = view.get("detailed_merge_status", "")
    return dict(
        title=f"MR !{iid} {view['web_url']}",
        head=(view.get("sha") or "")[:12],
        branches=f"{view['source_branch']} -> {view['target_branch']}",
        state={"opened": "open"}.get(view["state"], view["state"]),
        draft=view.get("draft", False),
        conflicts="yes" if view.get("has_conflicts") else "no",
        checks=checks,
        threads=threads,
        comments=comments,
        reviews=[],
        decision=status or "none",
        changes_requested=False,
        needs_approval=status == "not_approved",
    )


def verdict(s):
    blockers, people = [], []
    failed = [c for c in s["checks"] if c[0] == "fail"]
    pending = [c for c in s["checks"] if c[0] == "pending"]
    open_threads = [t for t in s["threads"] if not t[0]]
    if s["state"] != "open":
        return ERROR, [f"the PR is {s['state']}"], people
    if s["conflicts"] == "yes":
        blockers.append("conflicts with the base")
    if failed:
        blockers.append(f"{len(failed)} failing check(s)")
    if s["draft"]:
        blockers.append("draft")
    if open_threads:
        blockers.append(f"{len(open_threads)} unanswered review thread(s)")
    if s["comments"]:
        blockers.append(f"{len(s['comments'])} comment(s) since your last reply")
    if s["changes_requested"]:
        blockers.append("changes requested after the last push")
    if any(t[0] for t in s["threads"]):
        people.append("reviewer to read your thread replies")
    if s["needs_approval"]:
        people.append("an approval")
    if blockers:
        return BLOCKED, blockers, people
    if pending or s["conflicts"] == "unknown":
        return (
            PENDING,
            [f"{len(pending)} check(s) pending"] if pending else ["mergeability"],
            people,
        )
    return READY, [], people + ["the merge"]


def show(s):
    code, blockers, people = verdict(s)
    out = [s["title"], f"head {s['head']}  {s['branches']}  {s['state']}"]
    if s["draft"]:
        out.append("draft: yes")
    counts = {k: sum(c[0] == k for c in s["checks"]) for k in ("fail", "pending", "pass")}
    if s["checks"]:
        out.append(
            f"checks: {counts['fail']} failed, {counts['pending']} pending, {counts['pass']} passed"
        )
    else:
        out.append("checks: none reported; if the repo has CI, they may not have started yet")
    out += [
        f"  {state.upper():7} {name}  {link}"
        for state, name, link in s["checks"]
        if state != "pass"
    ]
    out.append(f"conflicts with base: {s['conflicts']}")
    out.append(f"review: {s['decision']}")
    for answered, where, who, body, ref in s["threads"]:
        mark = "answered, open" if answered else "UNANSWERED"
        out.append(f"  thread {mark}  {where}  {who}: {short(body)}  [{ref}]")
    for who, body in s["reviews"]:
        out.append(f"  review   {who}: {short(body)}")
    for who, body in s["comments"]:
        out.append(f"  comment  {who}: {short(body)}")
    label = {READY: "merge-ready", BLOCKED: "blocked", PENDING: "pending", ERROR: "not open"}[code]
    detail = "; ".join(blockers)
    out.append(f"verdict: {label}" + (f" ({detail})" if detail else ""))
    if people:
        out.append("waits on a person: " + ", ".join(people))
    print("\n".join(out))
    return code


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "pr", nargs="?", help="PR or MR number, URL, or branch; default: current branch"
    )
    ap.add_argument("--wait", action="store_true", help="block until no check is pending")
    ap.add_argument("--timeout", type=int, default=1800, help="seconds --wait gives up after")
    ap.add_argument("--interval", type=int, default=20, help="seconds between --wait reads")
    args = ap.parse_args()
    pr = [args.pr] if args.pr else []
    try:
        read = github if forge() == "github" else gitlab
        start = time.monotonic()
        state = read(pr)

        def waiting(s):
            # Checks can take a minute to register after a push, so "none yet" is not "none".
            fresh = not s["checks"] and time.monotonic() - start < 120
            return verdict(s)[0] == PENDING or (fresh and verdict(s)[0] == READY)

        while args.wait and waiting(state) and time.monotonic() < start + args.timeout:
            why = (verdict(state)[1] or ["no checks reported yet"])[0]
            print(f"pr_state: {why}; checking again in {args.interval}s", file=sys.stderr)
            time.sleep(args.interval)
            state = read(pr)
        return show(state)
    except (Failed, FileNotFoundError, KeyError, json.JSONDecodeError) as exc:
        print(f"pr_state: {exc}", file=sys.stderr)
        return ERROR


if __name__ == "__main__":
    sys.exit(main())
