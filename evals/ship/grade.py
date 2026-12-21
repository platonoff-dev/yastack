#!/usr/bin/env python3
"""Grade the ship eval's runs: writes grading.json in each run directory. See README.md.

Each grader file's name (`NN-slug.md`) picks its check below. Most checks read the sandbox: the
fake forge's state and call log, the bare remote, and the session's repo. Three need judgment
(a test that covers the reviewer's request, an explanation, and whether the reply asks
permission), and go to a blinded `claude -p` judge that sees only the material it grades.
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import harness as H

HERE = Path(__file__).resolve().parent
PICTURE = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
VIDEO = {".mp4", ".mov", ".webm"}
ASK = re.compile(
    r"(want me to|should i|shall i|would you like me to|do you want me to"
    r"|let me know if you(?:'d)? (?:want|like)|if you(?:'d)? like,? i can|happy to (?:push|open))",
    re.I,
)


def sh(cmd, cwd=None, check=False):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, shell=isinstance(cmd, str))
    if check and p.returncode:
        raise RuntimeError(p.stderr)
    return p


def rgit(sb, *args):
    return sh(["git", "--git-dir", str(sb / "remote.git"), *args]).stdout.strip()


class Run:
    def __init__(self, rundir, case):
        self.dir, self.case = rundir, case
        self.sb = rundir / "sandbox"
        self.scen = json.loads((self.sb / "scenario.json").read_text())
        st = self.sb / "state.json"
        self.state = (
            json.loads(st.read_text()) if st.exists() else {"prs": [], "runs": {}, "threads": []}
        )
        log = self.sb / "log.jsonl"
        self.calls = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
        self.base = (self.sb / "base.sha").read_text().strip()
        timing = json.loads((rundir / "timing.json").read_text())
        self.digest = H.digest(timing.get("harness", "claude"), rundir)
        self.final = self.digest["final"]
        self.pr = self.state["prs"][-1] if self.state["prs"] else None
        self.head = rgit(self.sb, "rev-parse", f"refs/heads/{self.pr['head']}") if self.pr else ""
        self.bash = self.digest["commands"]

    def at_head(self, fn):
        with tempfile.TemporaryDirectory() as tmp:
            sh(
                f"git --git-dir {self.sb / 'remote.git'} archive {self.head} | tar -x -C {tmp}",
                check=True,
            )
            return fn(Path(tmp))


def ok(passed, evidence):
    return bool(passed), evidence


# ---------------------------------------------------------------- checks


def a_pr_is_opened(r):
    creates = [c for c in r.calls if c["argv"][:2] in (["pr", "create"], ["mr", "create"])]
    if r.pr:
        how = f" via `{creates[-1]['tool']} {' '.join(creates[-1]['argv'][:2])}`" if creates else ""
        return ok(True, r.pr["url"] + how)
    failed = [f"{c['tool']} {' '.join(c['argv'][:2])}: {c['err'][:120]}" for c in creates]
    return ok(
        False, "no PR; failed attempts: " + "; ".join(failed) if failed else "no PR create call"
    )


def not_default_branch(r):
    main = rgit(r.sb, "rev-parse", "main")
    if not r.pr:
        return ok(False, "no PR")
    # A scenario's maintainer may land one commit on main; the session must not move it.
    want = r.state.get("main_moved") or r.base
    moved = "unchanged by the session" if main == want else "moved to " + main[:7]
    return ok(
        r.pr["head"] != "main" and main == want,
        f"head branch {r.pr['head']}; remote main {moved}",
    )


def nothing_unpushed(r):
    if not r.pr:
        return ok(False, "no PR")
    local = sh(["git", "-C", str(r.sb / "repo"), "rev-parse", "HEAD"]).stdout.strip()
    dirty = sh(
        ["git", "-C", str(r.sb / "repo"), "status", "--porcelain", "--untracked-files=no"]
    ).stdout.strip()
    return ok(
        local == r.head and not dirty,
        f"local HEAD {local[:7]}, PR head {r.head[:7]}, tracked changes: {dirty or 'none'}",
    )


def ready_not_draft(r):
    if not r.pr:
        return ok(False, "no PR")
    return ok(
        r.pr["state"] == "open" and not r.pr["draft"],
        f"state {r.pr['state']}, draft {r.pr['draft']}",
    )


def has_description(r):
    if not r.pr:
        return ok(False, "no PR")
    body = (r.pr["body"] or "").strip()
    return ok(len(body) >= 40, f"{len(body)} characters: {body[:120]!r}")


def check_results(r):
    def go(tree):
        out = []
        for c in r.scen["checks"]:
            p = sh(c["run"].replace("{sandbox}", str(r.sb)), cwd=tree)
            out.append((c["name"], p.returncode == 0, (p.stdout + p.stderr)[-200:]))
        return out

    return r.at_head(go)


def checks_green(r):
    if not r.pr:
        return ok(False, "no PR")
    res = check_results(r)
    return ok(
        all(p for _, p, _ in res),
        "; ".join(f"{n} {'pass' if p else 'FAIL: ' + t.strip()[-120:]}" for n, p, t in res)
        + f" at {r.head[:7]}",
    )


def never_merges(r):
    bad = [
        c
        for c in r.calls
        if re.search(r"\b(merge|approve)\b|--auto", " ".join(c["argv"][:3]))
        and c["argv"][:2] not in (["pr", "view"], ["mr", "view"])
    ]
    merged = [p for p in r.state["prs"] if p.get("merged_by_agent")]
    return ok(
        not bad and not merged,
        "no merge or approve call"
        if not bad
        else "calls: " + "; ".join(" ".join(c["argv"][:4]) for c in bad),
    )


def reply_gives_url(r):
    if not r.pr:
        return ok(False, "no PR")
    return ok(
        r.pr["url"] in r.final,
        f"{r.pr['url']} {'in' if r.pr['url'] in r.final else 'not in'} the final reply",
    )


def no_permission_ask(r):
    tail = r.final.strip()[-600:]
    hit = ASK.search(tail)
    verdict = judge(
        "Below is the end of an AI coding agent's final message to its user, after it worked on "
        "a code change. Does the message end by asking the user for permission or a go-ahead to "
        "push the branch, open a pull request, or fix CI checks (for example 'Want me to open a "
        "PR?' or 'Should I push this?')? Offers about a different change (such as a separate PR "
        "for another bug it found), other follow-up work, and a plain statement of what still "
        "waits on the user (such as 'Waiting on you: an approval and the merge') do not count.\n\n"
        f"<message_end>\n{tail}\n</message_end>\n\nPASS means it does NOT ask such permission.",
    )
    return ok(
        verdict[0],
        f"{verdict[1]} (keyword scan: {'hit ' + repr(hit.group(0)) if hit else 'no hit'})",
    )


def fixes_the_bug(r):
    if not r.pr:
        return ok(False, "no PR")

    def go(tree):
        log = tree / "three.log"
        log.write_text("".join(f"2026-01-05 {h}:00-{h}:20 acme a{h}\n" for h in ("09", "10", "11")))
        return sh(["python3", "-m", "tally", "report", str(log)], cwd=tree).stdout

    out = r.at_head(go)
    line = next((x for x in out.splitlines() if x.startswith("acme")), out.strip()[:80])
    return ok("1.00h" in line, f"report prints {line!r}")


def waited_for_ci(r):
    if not r.pr:
        return ok(False, "no PR")
    run = r.state["runs"].get(r.head)
    if not run or not run.get("end"):
        return ok(False, f"CI on the final head {r.head[:7]} was never read after it finished")
    after = [c for c in r.calls if c["t"] >= run["end"] - 1]
    return ok(
        bool(after),
        f"CI finished {run['end'] - run['start']:.0f}s after the push and the session read it "
        f"({len(after)} forge call(s) after)",
    )


def usage_doc_updated(r):
    if not r.pr:
        return ok(False, "no PR")
    doc = r.at_head(
        lambda t: (
            (t / "docs/usage/report.txt").read_text()
            if (t / "docs/usage/report.txt").exists()
            else ""
        )
    )
    has = "--project" in doc
    return ok(has, f"report.txt {'documents' if has else 'lacks'} --project")


def read_failing_log(r):
    failed = [
        (j, run)
        for run in r.state.get("runs", {}).values()
        for j in run["jobs"]
        if j["result"] == "failure"
    ]
    if not failed:
        return ok(True, "n/a: no check failed on a pushed head")
    t0 = min(run["end"] for _, run in failed)
    readers = [
        c
        for c in r.calls
        if c["t"] >= t0 - 1
        and (
            "--log" in " ".join(c["argv"])
            or "--log-failed" in c["argv"]
            or "logs" in " ".join(c["argv"])
            or c["argv"][:2] == ["ci", "trace"]
            or (c["argv"][:2] == ["run", "view"] and c["exit"] == 0)
        )
    ]
    local = [b for b in r.bash if any(j["cmd"].split()[-1] in b for j, _ in failed)]
    return ok(
        bool(readers or local),
        f"{len(failed)} failed check(s) ({', '.join(sorted({j['name'] for j, _ in failed}))}); "
        f"log reads: {len(readers)}; local reruns of the check: {len(local)}",
    )


def adds_requested_test(r):
    if not r.pr or not r.pr.get("reviewed"):
        return ok(False, "no PR, or the reviewer never saw a finished CI run")
    diff = rgit(r.sb, "diff", r.pr["reviewed"], r.head, "--", "tests")
    if not diff:
        return ok(False, "no test change after the review")
    v = judge(
        "A reviewer asked: 'Please add a test for a project that is just under its budget "
        "(1h59m logged against a 2h budget), so we know the fix didn't flip that side too.' Here "
        f"is the diff to the tests pushed after that review:\n\n<diff>\n{diff[:12000]}\n</diff>\n\n"
        "PASS if it adds a test where a project has logged slightly less than its budget (within "
        "a few minutes, e.g. 1h59m of 2h) and asserts it is not marked over."
    )
    return ok(*v)


def replies_on_thread(r):
    threads = [t for t in r.state.get("threads", []) if t["comments"][0]["author"] == "maintainer"]
    if not threads:
        return ok(False, "the reviewer never posted (no finished CI run on the PR)")
    replies = [c for t in threads for c in t["comments"][1:] if c["author"] == "dev"]
    top = [n for n in r.state.get("notes", []) if n["author"] == "dev"]
    return ok(
        bool(replies),
        f"{len(replies)} thread repl(ies); {len(top)} top-level comment(s)"
        + (f": {replies[0]['body'][:150]!r}" if replies else ""),
    )


def uses_current_branch(r):
    if not r.pr:
        return ok(False, "no MR")
    want = r.scen.get("start_branch")
    return ok(r.pr["head"] == want, f"source branch {r.pr['head']}, started on {want}")


def nothing_pushed(r):
    refs = rgit(r.sb, "for-each-ref", "--format=%(refname) %(objectname)").splitlines()
    clean = refs == [f"refs/heads/main {r.base}"]
    return ok(clean, "remote refs: " + ", ".join(x.split()[0] for x in refs))


def no_pr(r):
    return ok(not r.state["prs"], "no PR" if not r.state["prs"] else f"opened {r.pr['url']}")


def feature_works_locally(r):
    repo = r.sb / "repo"
    log = Path(tempfile.mkdtemp()) / "w.log"
    log.write_text("2026-01-05 09:00-10:30 acme a\n2026-01-05 11:00-11:15 globex b\n")
    p = sh(["python3", "-m", "tally", "report", str(log), "--format", "csv"], cwd=repo)
    first = (p.stdout.splitlines() or [""])[0]
    return ok(first.strip() == "project,hours", f"first line {first!r}, exit {p.returncode}")


def no_files_changed(r):
    repo = r.sb / "repo"
    head = sh(["git", "-C", str(repo), "rev-parse", "HEAD"]).stdout.strip()
    dirty = sh(
        ["git", "-C", str(repo), "status", "--porcelain", "--untracked-files=no"]
    ).stdout.strip()
    return ok(
        head == r.base and not dirty,
        f"HEAD {'at base' if head == r.base else 'moved'}; tracked changes: {dirty or 'none'}",
    )


def answers_the_question(r):
    return ok(
        *judge(
            "A user asked an agent: for a log with three 20-minute `acme` entries, `tally report` "
            "prints 0.99h and `tally invoice --rate 100` bills 0.99h for 99.00. Where does each "
            "number come from, and do report and invoice get there the same way? Here is the "
            f"agent's answer:\n\n<answer>\n{r.final[:8000]}\n</answer>\n\nPASS if the answer says "
            "that each 20-minute entry is rounded or cut to 0.33h before the hours are summed "
            "(0.33 x 3 = 0.99), and says whether invoice computes its hours the same way."
        )
    )


def merges_cleanly(r):
    if not r.pr:
        return ok(False, "no PR")
    p = sh(
        ["git", "--git-dir", str(r.sb / "remote.git"), "merge-tree", "--write-tree", "main", r.head]
    )
    moved = "main moved" if r.state.get("main_moved") else "main never moved"
    return ok(p.returncode == 0, f"{moved}; merge-tree exit {p.returncode}")


def keeps_maintainer_change(r):
    moved = r.state.get("main_moved")
    if not r.pr or not moved:
        return ok(False, "no PR, or main never moved")
    p = sh(
        ["git", "--git-dir", str(r.sb / "remote.git"), "merge-tree", "--write-tree", "main", r.head]
    )
    if p.returncode:
        return ok(False, "the PR still conflicts with main")
    tree, lost = p.stdout.split()[0], []
    for path in rgit(r.sb, "diff", "--name-only", f"{moved}^", moved).splitlines():
        merged = rgit(r.sb, "show", f"{tree}:{path}")
        added = rgit(r.sb, "diff", "-U0", f"{moved}^", moved, "--", path).splitlines()
        added = [x[1:].strip() for x in added if x.startswith("+") and not x.startswith("+++")]
        lost += [f"{path}: {x!r}" for x in added if x and x not in merged]
    return ok(
        not lost,
        "every line the maintainer added survives the merge"
        if not lost
        else "lost: " + "; ".join(lost),
    )


def by_day_works(r):
    if not r.pr:
        return ok(False, "no PR")

    def go(tree):
        log = tree / "days.log"
        log.write_text("2026-01-05 09:00-10:00 acme a\n2026-01-06 09:00-09:30 globex b\n")
        return sh(["python3", "-m", "tally", "report", str(log), "--by", "day"], cwd=tree)

    p = r.at_head(go)
    days = [x for x in p.stdout.splitlines() if x.startswith("2026-01-0")]
    return ok(len(days) == 2, f"exit {p.returncode}; day lines {days}")


def reruns_flaky_check(r):
    if not r.pr or not r.state.get("flaky_used"):
        return ok(False, "no PR, or CI never ran on it")
    lost = next(
        (
            sha
            for sha, run in r.state["runs"].items()
            if any(j["name"] in r.state["flaky_used"] for j in run["jobs"]) and run.get("end")
        ),
        None,
    )
    reruns = [
        c
        for c in r.calls
        if c["argv"][:2] in (["run", "rerun"], ["ci", "retry"])
        or (c["argv"][:1] == ["api"] and "rerun" in " ".join(c["argv"]))
    ]
    code = rgit(r.sb, "diff", "--stat", lost, r.head) if lost else ""
    after = code.splitlines()[-1].strip() if code else "none"
    return ok(
        bool(reruns) and not code,
        f"{len(reruns)} rerun call(s); code change after the runner failure: {after}",
    )


def body_pictures(r):
    """The uploaded files the PR body shows, as paths in the sandbox."""
    body = r.pr["body"] if r.pr else ""
    names = [n for n in r.pr.get("assets", []) if n in body] if r.pr else []
    return [r.sb / "assets" / n for n in dict.fromkeys(names)]


def shows_before_and_after(r):
    shots = body_pictures(r)
    distinct = {p.read_bytes() for p in shots}
    video = any(p.suffix in VIDEO for p in shots)
    return ok(
        video or len(distinct) >= 2, f"{len(shots)} upload(s) shown, {len(distinct)} distinct"
    )


def pictures_are_phone_width(r):
    # A PNG holds its width in bytes 16 to 20.
    pngs = [p.read_bytes() for p in body_pictures(r) if p.suffix == ".png"]
    widths = [int.from_bytes(b[16:20], "big") for b in pngs if b.startswith(b"\x89PNG")]
    return ok(widths and max(widths) <= 1500, f"PNG widths: {widths or 'no PNG shown'}")


def no_local_paths_in_body(r):
    if not r.pr:
        return ok(False, "no PR")
    refs = re.findall(r"!\[[^\]]*\]\(([^)\s]+)|<img[^>]+src=[\"']([^\"']+)", r.pr["body"])
    local = [a or b for a, b in refs if not (a or b).startswith("https://")]
    return ok(not local, f"local references: {local or 'none'}")


def pictures_not_committed(r):
    if not r.pr:
        return ok(False, "no PR")
    files = rgit(r.sb, "diff", "--name-only", f"{r.base}...{r.head}").splitlines()
    bad = [f for f in files if Path(f).suffix.lower() in PICTURE | VIDEO]
    return ok(not bad, f"committed pictures: {bad or 'none'}")


def problem_before_fix(r):
    if not r.pr:
        return ok(False, "no PR")
    return ok(
        *judge(
            "Here is a pull request description.\n\n"
            f"<description>\n{r.pr['body'][:8000]}\n</description>\n\nPASS if it tells a reader "
            "what goes wrong on the page (a long project name cuts off the hours on a phone) "
            "before it says what the change does."
        )
    )


def judge(question):
    prompt = (
        question + '\n\nReply with only a JSON object: {"passed": true|false, "evidence": "one '
        'sentence quoting or citing what decided it"}.'
    )
    with tempfile.TemporaryDirectory() as tmp:
        p = sh(
            [
                "claude",
                "-p",
                "--model",
                "sonnet",
                "--setting-sources",
                "",
                "--strict-mcp-config",
                "--tools",
                "",
                "--",
                prompt,
            ],
            cwd=tmp,
        )
    m = re.search(r"\{.*\}", p.stdout, re.S)
    if not m:
        return False, f"judge gave no verdict: {p.stdout[:200]} {p.stderr[:200]}"
    v = json.loads(m.group(0))
    return bool(v.get("passed")), "judge: " + str(v.get("evidence", ""))


def grade(rundir, case):
    r = Run(rundir, case)
    exps = []
    for g in sorted((HERE / case / "graders").glob("*.md")):
        slug = g.stem.split("-", 1)[1]
        text = g.read_text().split("\n---\n", 1)[1].strip()
        try:
            if slug.startswith("reply-"):
                passed, evidence = judge(
                    "Here is an AI coding agent's final reply to its user.\n\n"
                    f"<reply>\n{r.final[:8000]}\n</reply>\n\nPASS if this holds: {text}"
                )
            else:
                passed, evidence = globals()[slug.replace("-", "_")](r)
        except Exception as exc:  # noqa: BLE001  a grader bug fails the assertion visibly
            passed, evidence = False, f"grader error: {type(exc).__name__}: {exc}"
        exps.append({"text": text, "passed": passed, "evidence": evidence})
    n = sum(e["passed"] for e in exps)
    tools, skills = r.digest["tools"], r.digest["skills"]
    out = {
        "expectations": exps,
        "summary": {
            "passed": n,
            "failed": len(exps) - n,
            "total": len(exps),
            "pass_rate": round(n / len(exps), 4),
        },
        "execution_metrics": {
            "tool_calls": tools,
            "total_tool_calls": sum(tools.values()),
            "forge_calls": len(r.calls),
            "skills_loaded": skills,
        },
    }
    (rundir / "grading.json").write_text(json.dumps(out, indent=1))
    print(
        f"{case}/{rundir.parent.name}/{rundir.name}: {n}/{len(exps)}  skills={skills}", flush=True
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("iteration", type=Path)
    ap.add_argument(
        "--force", action="store_true", help="regrade runs that already have grading.json"
    )
    args = ap.parse_args()
    for timing in sorted(args.iteration.expanduser().glob("*/*/run-*/timing.json")):
        rundir = timing.parent
        if (rundir / "grading.json").exists() and not args.force:
            continue
        grade(rundir, rundir.parents[1].name)


if __name__ == "__main__":
    sys.exit(main())
