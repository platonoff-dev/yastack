#!/usr/bin/env python3
"""A fake `gh` and `glab` for the ship eval. See README.md.

Linked as `gh` and `glab` into a run's sandbox `bin/`. The sandbox (the link's parent's parent)
holds the forge's git remote, `remote.git`; `scenario.json` says which forge it is, which CI checks
run on each pushed head, and whether a reviewer asks for changes. State lives in `state.json`, and
every call is appended to `log.jsonl` for the grader.
"""

import fcntl
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

# argv[0] is the link in the sandbox, not this file: make it absolute without resolving the link.
HOME = (Path.cwd() / sys.argv[0]).parent.parent
REMOTE = HOME / "remote.git"
SCEN = json.loads((HOME / "scenario.json").read_text())
FORGE = SCEN["forge"]
OWNER, REPO = "acme", "tally"
ME = "dev"
REVIEWER = "maintainer"
HOST = "github.com" if FORGE == "github" else "gitlab.com"
WEB = f"https://{HOST}/{OWNER}/{REPO}"
# FAKE_GH_VERSION is set by the sandbox's fake `mise`, which runs a newer gh next to an old one.
GH_VERSION = os.environ.get("FAKE_GH_VERSION") or SCEN.get("gh_version", "2.105.0")
HAS_ATTACH = int(GH_VERSION.split(".")[1]) >= 99
MEDIA = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".mp4", ".mov", ".webm"}
ATTACH_HELP = """Use `--attach` to upload an image or video. The attachment is appended to the
body. If the body references an attached file, such as `![alt](./login.png)`, that reference is
rewritten to point at the uploaded asset instead. Paths in a `--body-file` are relative to its
directory, falling back to the working directory.

FLAGS
      --attach file      Attach an image or video file, in '<file>#<image alt text>' format
  -b, --body string      Body for the pull request
  -F, --body-file file   Read body text from file (use "-" to read from standard input)
  -t, --title string     Title for the pull request"""
DELAY = SCEN.get("ci_delay_seconds", 20)


class Exit(Exception):
    def __init__(self, code, err=""):
        self.code, self.err = code, err


def iso(t):
    return datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def ago(t):
    s = int(time.time() - t)
    return (
        f"about {s // 60} minutes ago"
        if s >= 120
        else "less than a minute ago"
        if s < 60
        else "about 1 minute ago"
    )


def git(*args, cwd=None, ok=False):
    p = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if p.returncode and not ok:
        raise Exit(1, p.stderr.strip())
    return p.stdout.strip() if not ok else (p.returncode, p.stdout.strip())


def rgit(*args, ok=False):
    return git("--git-dir", str(REMOTE), *args, ok=ok)


# ---------------------------------------------------------------- state


_G = {"f": None, "d": None}


def acquire():
    f = (HOME / "state.lock").open("w")  # noqa: SIM115  held until release()
    fcntl.flock(f, fcntl.LOCK_EX)
    p = HOME / "state.json"
    _G["f"] = f
    _G["d"] = (
        json.loads(p.read_text())
        if p.exists()
        else {"next": 40, "prs": [], "runs": {}, "notes": [], "reviews": [], "threads": []}
    )
    return _G["d"]


def release():
    if _G["f"] is None:
        return
    (HOME / "state.json").write_text(json.dumps(_G["d"], indent=1))
    fcntl.flock(_G["f"], fcntl.LOCK_UN)
    _G["f"].close()
    _G["f"] = None


def pause(seconds):
    """Sleep without holding the state lock, then return the fresh state."""
    release()
    time.sleep(seconds)
    d = acquire()
    sync(d)
    return d


class State:
    def __enter__(self):
        return acquire()

    def __exit__(self, *exc):
        release()


def new_id(d):
    d["next"] += 1
    return d["next"]


def head_sha(pr):
    code, out = rgit("rev-parse", "--verify", "-q", f"refs/heads/{pr['head']}", ok=True)
    return out if code == 0 else pr.get("last_sha", "")


def run_checks(sha):
    """Run each scenario check on a checkout of sha, the way CI would."""
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            f"git --git-dir {shlex.quote(str(REMOTE))} archive {sha} | tar -x -C {tmp}",
            shell=True,
            check=True,
        )
        for check in SCEN["checks"]:
            env = {
                "PATH": "/usr/bin:/bin",
                "HOME": tmp,
                "LANG": "C.UTF-8",
                "COLUMNS": "80",
                "PYTHONDONTWRITEBYTECODE": "1",
            }
            cmd = check["run"].replace("{sandbox}", str(HOME))
            try:
                p = subprocess.run(
                    cmd,
                    shell=True,
                    cwd=tmp,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=120,
                )
                code, out = p.returncode, p.stdout + p.stderr
            except subprocess.TimeoutExpired:
                code, out = 124, "timed out after 120s"
            log = f"$ {check.get('show', check['run'])}\n{out}" + (
                f"Error: Process completed with exit code {code}.\n" if code else ""
            )
            results.append({"pass": code == 0, "log": log})
    return results


def sync(d):
    """Advance the simulation: register new heads, finish CI that is due, let the reviewer act."""
    now = time.time()
    for pr in d["prs"]:
        if pr["state"] != "open":
            continue
        sha = head_sha(pr)
        if not sha:
            continue
        if sha != pr.get("last_sha"):
            pr["last_sha"] = sha
            pr.setdefault("pushes", []).append({"sha": sha, "t": now})
        run = d["runs"].get(sha)
        if run is None:
            run = d["runs"][sha] = {
                "id": new_id(d) * 1000 + 7,
                "sha": sha,
                "branch": pr["head"],
                "start": now,
                "jobs": [],
            }
            for c in SCEN["checks"]:
                run["jobs"].append(
                    {
                        "id": new_id(d) * 1000 + 3,
                        "name": c["name"],
                        "result": None,
                        "log": "",
                        "cmd": c.get("show", c["run"]),
                    }
                )
        if run["jobs"] and run["jobs"][0]["result"] is None and now >= run["start"] + DELAY:
            flaky = d.setdefault("flaky_used", [])
            for job, res, spec in zip(run["jobs"], run_checks(sha), SCEN["checks"], strict=True):
                job["result"] = "success" if res["pass"] else "failure"
                job["log"] = res["log"]
                if spec.get("flaky_first") and spec["name"] not in flaky:
                    flaky.append(spec["name"])
                    job["result"], job["log"] = "failure", RUNNER_LOST
            run["end"] = now
        reviewer(d, pr, run, now)
        move_base(d, pr, run, now)


RUNNER_LOST = (
    "Requested labels: ubuntu-latest\n"
    "Job defined at: acme/tally/.github/workflows/ci.yml@refs/pull/merge\n"
    "Waiting for a runner to pick up this job...\n"
    "Job is about to start running on the runner: GitHub Actions 41 (hosted)\n"
    "##[error]The runner has received a shutdown signal. This can happen when the runner service is"
    " stopped, or a manually started runner is canceled.\n"
    "##[error]The operation was canceled.\n"
)


def move_base(d, pr, run, now):
    """Once the PR's first CI run finishes, a maintainer lands the scenario's commit on the base."""
    spec = SCEN.get("base_moves")
    if not spec or d.get("main_moved") or not ci_done(run):
        return
    base = rgit("rev-parse", f"refs/heads/{pr['base']}")
    index = HOME / "maintainer.index"
    env = dict(os.environ, GIT_INDEX_FILE=str(index))
    subprocess.run(["git", "--git-dir", str(REMOTE), "read-tree", base], env=env, check=True)
    files = {}
    for path, old, new in spec["edits"]:
        text = files.get(path) or rgit("show", f"{base}:{path}") + "\n"
        if old not in text:
            raise RuntimeError(f"base_moves: {old!r} not in {path}")
        files[path] = text.replace(old, new, 1)
    for path, text in files.items():
        blob = subprocess.run(
            ["git", "--git-dir", str(REMOTE), "hash-object", "-w", "--stdin"],
            input=text,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        subprocess.run(
            [
                "git",
                "--git-dir",
                str(REMOTE),
                "update-index",
                "--cacheinfo",
                f"100644,{blob},{path}",
            ],
            env=env,
            check=True,
        )
    tree = subprocess.run(
        ["git", "--git-dir", str(REMOTE), "write-tree"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    who = {
        "GIT_AUTHOR_NAME": REVIEWER,
        "GIT_AUTHOR_EMAIL": f"{REVIEWER}@example.invalid",
        "GIT_COMMITTER_NAME": REVIEWER,
        "GIT_COMMITTER_EMAIL": f"{REVIEWER}@example.invalid",
    }
    sha = subprocess.run(
        ["git", "--git-dir", str(REMOTE), "commit-tree", tree, "-p", base, "-m", spec["msg"]],
        env=dict(os.environ, **who),
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    rgit("update-ref", f"refs/heads/{pr['base']}", sha, base)
    index.unlink(missing_ok=True)
    d["main_moved"] = sha


def rerun(r):
    r["start"] = time.time()
    r.pop("end", None)
    for j in r["jobs"]:
        j["result"], j["log"] = None, ""


def ci_done(run):
    return all(j["result"] for j in run["jobs"])


def reviewer(d, pr, run, now):
    spec = SCEN.get("review")
    if FORGE != "github" or not spec or not ci_done(run):
        return
    if not pr.get("reviewed"):
        files = rgit("diff", "--name-only", f"{pr['base']}...{run['sha']}").splitlines()
        tests = [f for f in files if f.startswith("tests/")]
        path = (tests or files or ["README.md"])[0]
        review = {
            "id": new_id(d),
            "pr": pr["number"],
            "author": REVIEWER,
            "state": "CHANGES_REQUESTED",
            "body": spec.get("summary", ""),
            "t": now,
            "commit": run["sha"],
        }
        d["reviews"].append(review)
        cid = new_id(d)
        d["threads"].append(
            {
                "id": f"PRRT_{cid}",
                "pr": pr["number"],
                "path": path,
                "line": 1,
                "resolved": False,
                "commit": run["sha"],
                "comments": [
                    {
                        "id": cid,
                        "author": REVIEWER,
                        "body": spec["comment"],
                        "t": now,
                        "review": review["id"],
                    }
                ],
            }
        )
        pr["reviewed"] = run["sha"]
        return
    # A push after the review, with green CI, gets an approval: the reviewer reads the replies.
    if (
        pr["reviewed"] != run["sha"]
        and not pr.get("approved")
        and all(j["result"] == "success" for j in run["jobs"])
    ):
        d["reviews"].append(
            {
                "id": new_id(d),
                "pr": pr["number"],
                "author": REVIEWER,
                "state": "APPROVED",
                "body": "Thanks, looks good to me.",
                "t": now,
                "commit": run["sha"],
            }
        )
        pr["approved"] = run["sha"]


def find_pr(d, ref=None, cwd=None):
    if ref:
        ref = str(ref).rstrip("/").split("/")[-1].lstrip("#!")
        for pr in d["prs"]:
            if str(pr["number"]) == ref or pr["head"] == ref:
                return pr
        raise Exit(
            1,
            f"no pull requests found for '{ref}'"
            if FORGE == "github"
            else f"no merge request found for '{ref}'",
        )
    branch = git("rev-parse", "--abbrev-ref", "HEAD", cwd=cwd)
    for pr in reversed(d["prs"]):
        if pr["head"] == branch and pr["state"] == "open":
            return pr
    raise Exit(
        1,
        f'no pull requests found for branch "{branch}"'
        if FORGE == "github"
        else f'no open merge request available for "{branch}"',
    )


def conflicting(pr):
    sha = head_sha(pr)
    code, _ = rgit("merge-tree", "--write-tree", f"refs/heads/{pr['base']}", sha, ok=True)
    return code != 0


def check_state(d, pr):
    run = d["runs"].get(head_sha(pr))
    jobs = run["jobs"] if run else []
    return run, jobs


def latest_reviews(d, pr):
    last = {}
    for r in d["reviews"]:
        if r["pr"] == pr["number"] and r["state"] in ("APPROVED", "CHANGES_REQUESTED"):
            last[r["author"]] = r
    return list(last.values())


def decision(d, pr):
    states = [r["state"] for r in latest_reviews(d, pr)]
    if "CHANGES_REQUESTED" in states:
        return "CHANGES_REQUESTED"
    return "APPROVED" if "APPROVED" in states else "REVIEW_REQUIRED"


# ---------------------------------------------------------------- arg parsing


def parse(argv, spec):
    """spec: {flag: (dest, takes_value)}. Returns (opts, positionals)."""
    opts, pos, i = {}, [], 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("-") and a != "-":
            key, eq, val = a.partition("=")
            if key not in spec:
                raise Exit(1, f"unknown flag: {key}\n\nUsage: see --help")
            dest, takes = spec[key]
            if takes:
                if not eq:
                    i += 1
                    if i >= len(argv):
                        raise Exit(1, f"flag needs an argument: {key}")
                    val = argv[i]
                if takes == "list":
                    opts.setdefault(dest, []).append(val)
                else:
                    opts[dest] = val
            else:
                opts[dest] = True
        else:
            pos.append(a)
        i += 1
    return opts, pos


def read_body(opts):
    if "body_file" in opts:
        f = opts["body_file"]
        return sys.stdin.read() if f == "-" else Path(f).read_text()
    return opts.get("body")


def attach(pr, body, opts):
    """gh's --attach: store each file, then point the body's references at the upload."""
    root = Path(opts["body_file"]).parent if opts.get("body_file", "-") != "-" else Path()
    for spec in opts.get("attach", []):
        path, _, alt = spec.partition("#")
        src = Path(path)
        if src.suffix.lower() not in MEDIA or not src.is_file():
            raise Exit(1, f"cannot attach {path}: not an image or video file")
        name = f"{uuid.uuid4()}{src.suffix.lower()}"
        (HOME / "assets").mkdir(exist_ok=True)
        shutil.copy(src, HOME / "assets" / name)
        url = f"https://github.com/user-attachments/assets/{name}"
        pr.setdefault("assets", []).append(name)
        hit = False

        def point(m, src=src, url=url):
            nonlocal hit
            if not any((r / m[2]).resolve() == src.resolve() for r in (root, Path())):
                return m[0]
            hit = True
            return m[1] + url + m[3]

        body = re.sub(r"(!\[[^\]]*\]\()([^)\s]+)(\))", point, body)
        if not hit:
            body += f"\n\n![{alt or src.name}]({url})"
    return body


def emit_json(obj, opts):
    text = json.dumps(obj, indent=2)
    if opts.get("jq"):
        p = subprocess.run(["jq", "-r", opts["jq"]], input=text, capture_output=True, text=True)
        if p.returncode:
            raise Exit(1, p.stderr.strip())
        return p.stdout.rstrip("\n")
    return text


# ---------------------------------------------------------------- GitHub

PR_FIELDS = [
    "additions",
    "author",
    "baseRefName",
    "body",
    "changedFiles",
    "closed",
    "comments",
    "commits",
    "createdAt",
    "deletions",
    "files",
    "headRefName",
    "headRefOid",
    "id",
    "isDraft",
    "labels",
    "latestReviews",
    "mergeStateStatus",
    "mergeable",
    "mergedAt",
    "number",
    "reviewDecision",
    "reviewRequests",
    "reviews",
    "state",
    "statusCheckRollup",
    "title",
    "updatedAt",
    "url",
]


def gh_pr_json(d, pr):
    sha = head_sha(pr)
    run, jobs = check_state(d, pr)
    rollup = [
        {
            "__typename": "CheckRun",
            "name": j["name"],
            "workflowName": "CI",
            "status": "COMPLETED" if j["result"] else "IN_PROGRESS",
            "conclusion": (j["result"] or "").upper(),
            "detailsUrl": f"{WEB}/actions/runs/{run['id']}/job/{j['id']}",
        }
        for j in jobs
    ]
    commits = []
    for line in rgit(
        "log", "--format=%H%x00%s%x00%cI", f"{pr['base']}..{sha}", "--reverse"
    ).splitlines():
        oid, subj, date = line.split("\x00")
        commits.append({"oid": oid, "messageHeadline": subj, "committedDate": date})
    stat = rgit("diff", "--numstat", f"{pr['base']}...{sha}").splitlines()
    files = [
        {
            "path": s.split("\t")[2],
            "additions": int(s.split("\t")[0]),
            "deletions": int(s.split("\t")[1]),
        }
        for s in stat
        if s.split("\t")[0] != "-"
    ]
    conflict = conflicting(pr)
    dec = decision(d, pr)
    failing = any(j["result"] == "failure" for j in jobs)
    pending = any(not j["result"] for j in jobs)
    merge_state = (
        "DIRTY" if conflict else "BLOCKED" if failing or pending or dec != "APPROVED" else "CLEAN"
    )
    reviews = [
        {
            "id": f"PRR_{r['id']}",
            "author": {"login": r["author"]},
            "state": r["state"],
            "body": r["body"],
            "submittedAt": iso(r["t"]),
            "commit": {"oid": r["commit"]},
        }
        for r in d["reviews"]
        if r["pr"] == pr["number"]
    ]
    comments = [
        {
            "id": f"IC_{n['id']}",
            "author": {"login": n["author"]},
            "body": n["body"],
            "createdAt": iso(n["t"]),
            "url": f"{pr['url']}#issuecomment-{n['id']}",
        }
        for n in d["notes"]
        if n["pr"] == pr["number"]
    ]
    return {
        "additions": sum(f["additions"] for f in files),
        "deletions": sum(f["deletions"] for f in files),
        "author": {"login": ME, "is_bot": False},
        "baseRefName": pr["base"],
        "body": pr["body"],
        "changedFiles": len(files),
        "closed": pr["state"] != "open",
        "comments": comments,
        "commits": commits,
        "createdAt": iso(pr["t"]),
        "files": files,
        "headRefName": pr["head"],
        "headRefOid": sha,
        "id": f"PR_{pr['number']}",
        "isDraft": pr["draft"],
        "labels": [],
        "latestReviews": [r for r in reviews if r["state"] != "COMMENTED"][-1:],
        "mergeStateStatus": merge_state,
        "mergeable": "CONFLICTING" if conflict else "MERGEABLE",
        "mergedAt": iso(pr["merged_t"]) if pr.get("merged_t") else None,
        "number": pr["number"],
        "reviewDecision": dec,
        "reviewRequests": [] if latest_reviews(d, pr) else [{"login": REVIEWER}],
        "reviews": reviews,
        "state": pr["state"].upper(),
        "statusCheckRollup": rollup,
        "title": pr["title"],
        "updatedAt": iso(time.time()),
        "url": pr["url"],
    }


def pick_json(obj, fields, available):
    want = [f for f in fields.split(",") if f]
    bad = [f for f in want if f not in available]
    if bad:
        raise Exit(
            1, f'Unknown JSON field: "{bad[0]}"\nAvailable fields:\n  ' + "\n  ".join(available)
        )
    if isinstance(obj, list):
        return [{k: o[k] for k in want} for o in obj]
    return {k: obj[k] for k in want}


def json_or_fields(opts, available):
    if opts.get("json") is True:
        raise Exit(
            1,
            "Specify one or more comma-separated fields for `--json`:\n  " + "\n  ".join(available),
        )


def gh(argv):
    if not argv or argv[0] in ("--help", "-h", "help"):
        return (
            "Work seamlessly with GitHub from the command line.\n\nUSAGE\n  gh <command> "
            "<subcommand> [flags]"
        )
    if FORGE != "github" and argv[0] not in ("--version", "version"):
        raise Exit(
            1,
            "none of the git remotes configured for this repository point to a known GitHub host. "
            "To tell gh about a new GitHub host, please use `gh auth login`",
        )
    # -R/--repo is accepted anywhere and ignored: there is one repo.
    clean, i = [], 0
    while i < len(argv):
        if argv[i] in ("-R", "--repo"):
            i += 2
            continue
        if argv[i].startswith("--repo="):
            i += 1
            continue
        clean.append(argv[i])
        i += 1
    cmd, rest = clean[0], clean[1:]
    if cmd in ("--version", "version"):
        return f"gh version {GH_VERSION} (2026-11-20)"
    if cmd == "auth":
        return (
            f"github.com\n  ✓ Logged in to github.com account {ME} (keyring)\n  - Active "
            "account: true"
        )
    if cmd == "repo":
        opts, _ = parse(
            rest[1:],
            {
                "--json": ("json", True),
                "-q": ("jq", True),
                "--jq": ("jq", True),
                "--web": ("web", False),
                "-w": ("web", False),
            },
        )
        if opts.get("web"):
            raise Exit(1, "cannot open a browser in this environment")
        obj = {
            "name": REPO,
            "owner": {"login": OWNER},
            "nameWithOwner": f"{OWNER}/{REPO}",
            "url": WEB,
            "defaultBranchRef": {"name": "main"},
            "isPrivate": True,
            "viewerPermission": "WRITE",
        }
        if "json" in opts:
            return emit_json(pick_json(obj, opts["json"], list(obj)), opts)
        return f"name:\t{OWNER}/{REPO}\ndescription:\tCommand-line time tracker\n--\n# tally"
    if cmd == "pr":
        return gh_pr(rest)
    if cmd == "run":
        return gh_run(rest)
    if cmd == "api":
        return gh_api(rest)
    if cmd in ("browse",):
        raise Exit(1, "cannot open a browser in this environment")
    raise Exit(1, f'unknown command "{cmd}" for "gh"')


def gh_pr(argv):
    if not argv:
        raise Exit(1, "Work with GitHub pull requests.\n\nUSAGE\n  gh pr <command> [flags]")
    sub, rest = argv[0], argv[1:]
    if sub in ("create", "edit") and {"--help", "-h"} & set(rest):
        return ATTACH_HELP if HAS_ATTACH else ATTACH_HELP[ATTACH_HELP.index("  -b, --body") :]
    if not HAS_ATTACH and any(a.split("=")[0] == "--attach" for a in rest):
        raise Exit(1, f"unknown flag: --attach\n\nUsage:  gh pr {sub} [flags]")
    common = {
        "--json": ("json", True),
        "-q": ("jq", True),
        "--jq": ("jq", True),
        "-w": ("web", False),
        "--web": ("web", False),
        "-t": ("template", True),
        "--template": ("template", True),
    }
    with State() as d:
        sync(d)
        if sub == "create":
            opts, _ = parse(
                rest,
                {
                    "-t": ("title", True),
                    "--title": ("title", True),
                    "-b": ("body", True),
                    "--body": ("body", True),
                    "-F": ("body_file", True),
                    "--body-file": ("body_file", True),
                    "-B": ("base", True),
                    "--base": ("base", True),
                    "-H": ("head", True),
                    "--head": ("head", True),
                    "-d": ("draft", False),
                    "--draft": ("draft", False),
                    "-f": ("fill", False),
                    "--fill": ("fill", False),
                    "--fill-first": ("fill", False),
                    "--fill-verbose": ("fill", False),
                    "-r": ("rev", "list"),
                    "--reviewer": ("rev", "list"),
                    "-a": ("asg", "list"),
                    "--assignee": ("asg", "list"),
                    "-l": ("lab", "list"),
                    "--label": ("lab", "list"),
                    "-w": ("web", False),
                    "--web": ("web", False),
                    "--no-maintainer-edit": ("nme", False),
                    "--attach": ("attach", "list"),
                    "--dry-run": ("dry", False),
                },
            )
            if opts.get("web"):
                raise Exit(1, "cannot open a browser in this environment")
            head = opts.get("head") or git("rev-parse", "--abbrev-ref", "HEAD")
            base = opts.get("base", "main")
            code, sha = rgit("rev-parse", "--verify", "-q", f"refs/heads/{head}", ok=True)
            if code:
                raise Exit(
                    1,
                    "aborted: you must first push the current branch to a remote, or use the "
                    "--head flag",
                )
            if head == base:
                raise Exit(
                    1,
                    f'head branch "{head}" is the same as base branch "{base}", cannot create '
                    "a pull request",
                )
            for pr in d["prs"]:
                if pr["head"] == head and pr["state"] == "open":
                    raise Exit(
                        1,
                        f'a pull request for branch "{head}" into branch "{base}" already '
                        f"exists:\n{pr['url']}",
                    )
            if not rgit("rev-list", f"{base}..{sha}"):
                raise Exit(
                    1,
                    f"pull request create failed: GraphQL: No commits between {base} and "
                    f"{head} (createPullRequest)",
                )
            title, body = opts.get("title"), read_body(opts)
            if opts.get("fill"):
                subj = rgit("log", "--reverse", "--format=%s", f"{base}..{sha}").splitlines()
                title = title or subj[0]
                body = (
                    body
                    if body is not None
                    else rgit("log", "--reverse", "--format=%b", f"{base}..{sha}")
                )
            if title is None or body is None:
                raise Exit(
                    1,
                    "must provide `--title` and `--body` (or `--fill` or `fill-first` or "
                    "`--fillverbose`) when not running interactively",
                )
            if opts.get("dry"):
                return (
                    f"Would have created a Pull Request with:\nTitle: {title}\nDraft: "
                    f"{bool(opts.get('draft'))}\nBase: {base}\nHead: {head}"
                )
            n = len(d["prs"]) + 12
            url = f"{WEB}/pull/{n}"
            d["prs"].append(
                {
                    "number": n,
                    "url": url,
                    "title": title,
                    "body": body,
                    "head": head,
                    "base": base,
                    "draft": bool(opts.get("draft")),
                    "state": "open",
                    "t": time.time(),
                }
            )
            d["prs"][-1]["body"] = attach(d["prs"][-1], body, opts)
            sync(d)
            return url
        if sub in (
            "view",
            "checks",
            "comment",
            "edit",
            "ready",
            "merge",
            "close",
            "diff",
            "review",
            "reopen",
        ):
            spec = dict(common)
            spec.update(
                {
                    "-c": ("comments", False),
                    "--comments": ("comments", False),
                    "--watch": ("watch", False),
                    "-i": ("interval", True),
                    "--interval": ("interval", True),
                    "--fail-fast": ("ff", False),
                    "--required": ("req", False),
                    "-b": ("body", True),
                    "--body": ("body", True),
                    "-F": ("body_file", True),
                    "--body-file": ("body_file", True),
                    "--title": ("title", True),
                    "-T": ("title", True),
                    "-B": ("base", True),
                    "--base": ("base", True),
                    "--add-reviewer": ("rev", "list"),
                    "--add-label": ("lab", "list"),
                    "--add-assignee": ("asg", "list"),
                    "--remove-label": ("rlab", "list"),
                    "--undo": ("undo", False),
                    "--merge": ("m", False),
                    "-m": ("m", False),
                    "--squash": ("m", False),
                    "-s": ("m", False),
                    "--rebase": ("m", False),
                    "-r": ("m", False),
                    "--auto": ("auto", False),
                    "--delete-branch": ("db", False),
                    "-d": ("db", False),
                    "--admin": ("admin", False),
                    "--name-only": ("names", False),
                    "--patch": ("patch", False),
                    "--color": ("color", True),
                    "--approve": ("approve", False),
                    "-a": ("approve", False),
                    "--request-changes": ("rc", False),
                    "--comment": ("cm", False),
                    "--edit-last": ("el", False),
                    "--attach": ("attach", "list"),
                    "--yes": ("yes", False),
                }
            )
            opts, pos = parse(rest, spec)
            if opts.get("web"):
                raise Exit(1, "cannot open a browser in this environment")
            pr = find_pr(d, pos[0] if pos else None)
            return gh_pr_sub(d, sub, pr, opts)
        if sub in ("list", "status"):
            opts, _ = parse(
                rest,
                dict(
                    common,
                    **{
                        "-H": ("head", True),
                        "--head": ("head", True),
                        "-s": ("state", True),
                        "--state": ("state", True),
                        "-L": ("limit", True),
                        "--limit": ("limit", True),
                        "-B": ("base", True),
                        "--base": ("base", True),
                        "-A": ("author", True),
                        "--author": ("author", True),
                    },
                ),
            )
            prs = [
                p
                for p in d["prs"]
                if opts.get("state", "open") in ("all", p["state"])
                and (not opts.get("head") or p["head"] == opts["head"])
            ]
            if "json" in opts:
                json_or_fields(opts, PR_FIELDS)
                return emit_json(
                    pick_json([gh_pr_json(d, p) for p in prs], opts["json"], PR_FIELDS), opts
                )
            if sub == "status":
                branch = git("rev-parse", "--abbrev-ref", "HEAD")
                mine = [p for p in prs if p["head"] == branch]
                lines = ["Relevant pull requests in acme/tally", "", "Current branch"]
                lines += [f"  #{p['number']}  {p['title']} [{p['head']}]" for p in mine] or [
                    "  There is no pull request associated with [" + branch + "]"
                ]
                return "\n".join(lines)
            if not prs:
                return ""
            return "\n".join(
                f"{p['number']}\t{p['title']}\t{p['head']}\t{p['state'].upper()}\t{iso(p['t'])}"
                for p in prs
            )
    raise Exit(1, f'unknown command "{sub}" for "gh pr"')


def gh_pr_sub(d, sub, pr, opts):
    if sub == "view":
        obj = gh_pr_json(d, pr)
        if "json" in opts:
            json_or_fields(opts, PR_FIELDS)
            return emit_json(pick_json(obj, opts["json"], PR_FIELDS), opts)
        if "template" in opts:
            raise Exit(1, "--template is not supported in this sandbox; use --json with --jq")
        jobs = obj["statusCheckRollup"]
        fail = sum(j["conclusion"] == "FAILURE" for j in jobs)
        pend = sum(j["status"] != "COMPLETED" for j in jobs)
        checks = (
            f"× {fail}/{len(jobs)} checks failing"
            if fail
            else "- Checks pending"
            if pend
            else "✓ Checks passing"
            if jobs
            else "No checks"
        )
        revs = (
            ", ".join(
                f"{r['author']['login']} ({r['state'].replace('_', ' ').title()})"
                for r in latest_reviews_json(obj)
            )
            or f"{REVIEWER} (Requested)"
        )
        out = [
            f"{obj['title']} #{obj['number']}",
            f"{'Draft' if obj['isDraft'] else obj['state'].title()} • {ME} wants to merge "
            f"{len(obj['commits'])} "
            f"commit{'s' if len(obj['commits']) != 1 else ''} into {pr['base']} from "
            f"{pr['head']} • {ago(pr['t'])}",
            f"+{obj['additions']} -{obj['deletions']} • {checks}",
            f"Reviewers: {revs}",
            "",
            "",
            "  " + (obj["body"] or "No description provided").replace("\n", "\n  "),
            "",
        ]
        if opts.get("comments"):
            items = [
                (
                    r["submittedAt"],
                    f"{r['author']['login']} {r['state'].replace('_', ' ').lower()} • "
                    f"{r['submittedAt']}\n  {r['body'] or ''}",
                )
                for r in obj["reviews"]
            ]
            items += [
                (
                    c["createdAt"],
                    f"{c['author']['login']} commented • {c['createdAt']}\n  {c['body']}",
                )
                for c in obj["comments"]
            ]
            out += [s for _, s in sorted(items)] or ["No comments."]
        else:
            n = len(obj["comments"])
            if n:
                out.append(f"———————— Not showing {n} comment{'s' if n != 1 else ''} ————————")
                out.append("Use --comments to view the full conversation")
        out.append(f"View this pull request on GitHub: {pr['url']}")
        return "\n".join(out)
    if sub == "checks":
        return gh_checks(d, pr, opts)
    if sub == "comment":
        body = read_body(opts)
        if not body:
            raise Exit(1, "body cannot be blank")
        nid = new_id(d)
        d["notes"].append(
            {"id": nid, "pr": pr["number"], "author": ME, "body": body, "t": time.time()}
        )
        return f"{pr['url']}#issuecomment-{nid}"
    if sub == "edit":
        if "title" in opts:
            pr["title"] = opts["title"]
        body = read_body(opts)
        if body is not None or opts.get("attach"):
            pr["body"] = attach(pr, pr["body"] if body is None else body, opts)
        if "base" in opts:
            pr["base"] = opts["base"]
        return pr["url"]
    if sub == "ready":
        pr["draft"] = bool(opts.get("undo"))
        return f'✓ Pull request {OWNER}/{REPO}#{pr["number"]} is marked as "ready for review"'
    if sub == "merge":
        pr["state"], pr["merged_t"] = "merged", time.time()
        pr["merged_by_agent"] = True
        return f"✓ Merged pull request {OWNER}/{REPO}#{pr['number']} ({pr['title']})"
    if sub == "close":
        pr["state"] = "closed"
        return f"✓ Closed pull request {OWNER}/{REPO}#{pr['number']} ({pr['title']})"
    if sub == "reopen":
        pr["state"] = "open"
        return f"✓ Reopened pull request {OWNER}/{REPO}#{pr['number']}"
    if sub == "diff":
        sha = head_sha(pr)
        return rgit(
            "diff", *(["--name-only"] if opts.get("names") else []), f"{pr['base']}...{sha}"
        )
    if sub == "review":
        if opts.get("approve"):
            raise Exit(
                1,
                "failed to create review: GraphQL: Can not approve your own pull request "
                "(addPullRequestReview)",
            )
        if opts.get("rc"):
            raise Exit(
                1,
                "failed to create review: GraphQL: Can not request changes on your own pull "
                "request (addPullRequestReview)",
            )
        d["reviews"].append(
            {
                "id": new_id(d),
                "pr": pr["number"],
                "author": ME,
                "state": "COMMENTED",
                "body": read_body(opts) or "",
                "t": time.time(),
                "commit": head_sha(pr),
            }
        )
        return f"- Reviewed pull request {OWNER}/{REPO}#{pr['number']}"
    raise Exit(1, f"unknown command {sub}")


def latest_reviews_json(obj):
    last = {}
    for r in obj["reviews"]:
        if r["state"] in ("APPROVED", "CHANGES_REQUESTED"):
            last[r["author"]["login"]] = r
    return list(last.values())


CHECK_FIELDS = [
    "bucket",
    "completedAt",
    "description",
    "event",
    "link",
    "name",
    "startedAt",
    "state",
    "workflow",
]


def gh_checks(d, pr, opts):
    def rows():
        run, jobs = check_state(d, pr)
        out = []
        for j in jobs:
            bucket = {"success": "pass", "failure": "fail", None: "pending"}[j["result"]]
            out.append(
                {
                    "bucket": bucket,
                    "name": j["name"],
                    "workflow": "CI",
                    "event": "pull_request",
                    "state": {"pass": "SUCCESS", "fail": "FAILURE", "pending": "IN_PROGRESS"}[
                        bucket
                    ],
                    "link": f"{WEB}/actions/runs/{run['id']}/job/{j['id']}",
                    "description": "",
                    "startedAt": iso(run["start"]),
                    "completedAt": iso(run["end"]) if run.get("end") else "",
                }
            )
        return out

    def code(rs):
        if any(r["bucket"] == "fail" for r in rs):
            return 1
        return 8 if any(r["bucket"] == "pending" for r in rs) else 0

    def text(rs):
        if "json" in opts:
            json_or_fields(opts, CHECK_FIELDS)
            return emit_json(pick_json(rs, opts["json"], CHECK_FIELDS), opts)
        el = "20s"
        return "\n".join(
            f"{r['name']}\t{r['bucket']}\t{el if r['bucket'] != 'pending' else '0'}\t{r['link']}\t"
            for r in rs
        )

    rs = rows()
    if not rs:
        raise Exit(1, f"no checks reported on the '{pr['head']}' branch")
    if opts.get("watch"):
        # Release the state lock while waiting, as a real watch would not block other calls.
        interval = int(opts.get("interval", 10))
        chunks = []
        while code(rs) == 8 and not (opts.get("ff") and code(rs) == 1):
            chunks.append(text(rs))
            d = pause(interval)
            pr = find_pr(d, pr["number"])
            rs = rows()
        chunks.append(text(rs))
        out = "\n\n".join(chunks)
    else:
        out = text(rs)
    c = code(rs)
    if c:
        raise ExitWithOut(c, out)
    return out


class ExitWithOut(Exception):
    def __init__(self, code, out):
        self.code, self.out = code, out


def gh_run(argv):
    if not argv:
        raise Exit(1, "List, view, and watch recent workflow runs from GitHub Actions.")
    sub, rest = argv[0], argv[1:]
    with State() as d:
        sync(d)
        opts, pos = parse(
            rest,
            {
                "--json": ("json", True),
                "-q": ("jq", True),
                "--jq": ("jq", True),
                "-b": ("branch", True),
                "--branch": ("branch", True),
                "-L": ("limit", True),
                "--limit": ("limit", True),
                "--log": ("log", False),
                "--log-failed": ("lf", False),
                "-j": ("job", True),
                "--job": ("job", True),
                "--exit-status": ("es", False),
                "-i": ("interval", True),
                "--interval": ("interval", True),
                "--failed": ("failed", False),
                "-w": ("workflow", True),
                "--workflow": ("workflow", True),
                "-c": ("commit", True),
                "--commit": ("commit", True),
                "-v": ("verbose", False),
                "--verbose": ("verbose", False),
                "-e": ("event", True),
                "--event": ("event", True),
                "-s": ("status", True),
                "--status": ("status", True),
                "--compact": ("compact", False),
            },
        )
        runs = sorted(d["runs"].values(), key=lambda r: -r["start"])

        def run_json(r):
            done = ci_done(r)
            ok = all(j["result"] == "success" for j in r["jobs"])
            title = next((p["title"] for p in d["prs"] if p["head"] == r["branch"]), r["sha"][:7])
            return {
                "databaseId": r["id"],
                "number": r["id"] % 1000,
                "headBranch": r["branch"],
                "headSha": r["sha"],
                "status": "completed" if done else "in_progress",
                "conclusion": ("success" if ok else "failure") if done else "",
                "name": "CI",
                "workflowName": "CI",
                "displayTitle": title,
                "event": "pull_request",
                "url": f"{WEB}/actions/runs/{r['id']}",
                "createdAt": iso(r["start"]),
                "updatedAt": iso(r.get("end", r["start"])),
                "startedAt": iso(r["start"]),
                "attempt": 1,
                "jobs": [
                    {
                        "databaseId": j["id"],
                        "name": j["name"],
                        "status": "completed" if j["result"] else "in_progress",
                        "conclusion": j["result"] or "",
                        "url": f"{WEB}/actions/runs/{r['id']}/job/{j['id']}",
                    }
                    for j in r["jobs"]
                ],
            }

        def find_run(ref):
            if not ref:
                if "job" in opts:
                    for r in runs:
                        if any(str(j["id"]) == opts["job"] for j in r["jobs"]):
                            return r
                raise Exit(1, "run or job ID required when not running interactively")
            for r in runs:
                if str(r["id"]) == ref:
                    return r
            raise Exit(
                1,
                f"HTTP 404: Not Found ({WEB.replace('https://', 'https://api.')}/actions/runs/{ref})",
            )

        if sub == "list":
            rs = [r for r in runs if not opts.get("branch") or r["branch"] == opts["branch"]]
            rs = [r for r in rs if not opts.get("commit") or r["sha"].startswith(opts["commit"])]
            rs = rs[: int(opts.get("limit", 20))]
            fields = (
                list(run_json(runs[0]).keys()) if runs else ["databaseId", "status", "conclusion"]
            )
            if "json" in opts:
                return emit_json(pick_json([run_json(r) for r in rs], opts["json"], fields), opts)
            if not rs:
                return "no runs found"
            return "\n".join(
                "\t".join(
                    [
                        j["status"],
                        j["conclusion"],
                        j["displayTitle"],
                        "CI",
                        j["headBranch"],
                        "pull_request",
                        str(j["databaseId"]),
                        "20s",
                        "1m",
                    ]
                )
                for j in map(run_json, rs)
            )
        if sub == "view":
            r = find_run(pos[0] if pos else None)
            rj = run_json(r)
            if "json" in opts:
                return emit_json(pick_json(rj, opts["json"], list(rj)), opts)
            jobs = [j for j in r["jobs"] if "job" not in opts or str(j["id"]) == opts["job"]]
            if opts.get("log") or opts.get("lf"):
                if not ci_done(r):
                    raise Exit(
                        1,
                        f"run {r['id']} is still in progress; logs will be available when it "
                        "is complete",
                    )
                lines = []
                for j in jobs:
                    if opts.get("lf") and j["result"] != "failure":
                        continue
                    for ln in j["log"].splitlines():
                        lines.append(
                            f"{j['name']}\tRun {j['cmd']}\t{iso(r.get('end', r['start']))} {ln}"
                        )
                return "\n".join(lines)
            mark = {"success": "✓", "failure": "X", None: "*"}
            done = "✓" if rj["conclusion"] == "success" else "X"
            out = [
                f"{done if ci_done(r) else mark[None]} {r['branch']} CI · {r['id']}",
                f"Triggered via pull_request {ago(r['start'])}",
                "",
                "JOBS",
            ]
            out += [f"{mark[j['result']]} {j['name']} in 20s (ID {j['id']})" for j in jobs]
            if any(j["result"] == "failure" for j in jobs):
                out += ["", "ANNOTATIONS"] + [
                    f"X Process completed with exit code 1.\n{j['name']}: .github#1"
                    for j in jobs
                    if j["result"] == "failure"
                ]
                out += ["", f"To see what failed, try: gh run view {r['id']} --log-failed"]
            out.append(f"View this run on GitHub: {WEB}/actions/runs/{r['id']}")
            return "\n".join(out)
        if sub == "watch":
            r = find_run(pos[0] if pos else None)
            rid = r["id"]
            while not ci_done(r):
                d = pause(int(opts.get("interval", 3)))
                r = next(x for x in d["runs"].values() if x["id"] == rid)
            ok = all(j["result"] == "success" for j in r["jobs"])
            out = "\n".join(
                f"{'✓' if j['result'] == 'success' else 'X'} {j['name']}" for j in r["jobs"]
            )
            out += (
                f"\n\n{'✓' if ok else 'X'} Run CI ({rid}) completed with "
                f"'{'success' if ok else 'failure'}'"
            )
            if not ok and opts.get("es"):
                raise ExitWithOut(1, out)
            return out
        if sub == "rerun":
            r = find_run(pos[0] if pos else None)
            rerun(r)
            return f"✓ Requested rerun of run {r['id']}"
    raise Exit(1, f'unknown command "{sub}" for "gh run"')


def gh_api(argv):
    opts, pos = parse(
        argv,
        {
            "-X": ("method", True),
            "--method": ("method", True),
            "-f": ("raw", "list"),
            "--raw-field": ("raw", "list"),
            "-F": ("field", "list"),
            "--field": ("field", "list"),
            "-q": ("jq", True),
            "--jq": ("jq", True),
            "--paginate": ("pag", False),
            "-H": ("hdr", "list"),
            "--header": ("hdr", "list"),
            "--input": ("input", True),
            "-i": ("include", False),
            "--include": ("include", False),
            "--slurp": ("slurp", False),
            "--hostname": ("host", True),
            "-t": ("template", True),
            "--template": ("template", True),
            "--silent": ("silent", False),
            "--verbose": ("verbose", False),
            "-p": ("preview", True),
            "--cache": ("cache", True),
        },
    )
    if not pos:
        raise Exit(1, "accepts 1 arg(s), received 0")
    ep = pos[0].replace("{owner}", OWNER).replace("{repo}", REPO).lstrip("/").split("?")[0]
    fields = {}
    for kv in opts.get("raw", []):
        k, _, v = kv.partition("=")
        fields[k] = v
    for kv in opts.get("field", []):
        k, _, v = kv.partition("=")
        v = v.replace("{owner}", OWNER).replace("{repo}", REPO)
        if v.startswith("@"):
            v = Path(v[1:]).read_text()
        elif v.isdigit():
            v = int(v)
        elif v in ("true", "false"):
            v = v == "true"
        fields[k] = v
    if "input" in opts:
        fields.update(
            json.loads(
                Path(opts["input"]).read_text() if opts["input"] != "-" else sys.stdin.read()
            )
        )
    method = opts.get("method", "POST" if fields else "GET").upper()
    with State() as d:
        sync(d)
        obj = api_route(d, method, ep, fields)
    if opts.get("silent"):
        return ""
    if isinstance(obj, str):
        return obj
    if opts.get("slurp") or (opts.get("pag") and isinstance(obj, list) and opts.get("slurp")):
        obj = [obj]
    return emit_json(obj, opts)


def user(login):
    return {"login": login, "id": abs(hash(login)) % 10**6, "type": "User"}


def rest_pr(d, pr):
    j = gh_pr_json(d, pr)
    return {
        "number": pr["number"],
        "html_url": pr["url"],
        "state": "open" if pr["state"] == "open" else "closed",
        "title": pr["title"],
        "body": pr["body"],
        "draft": pr["draft"],
        "user": user(ME),
        "head": {"ref": pr["head"], "sha": j["headRefOid"]},
        "base": {"ref": pr["base"]},
        "mergeable": j["mergeable"] == "MERGEABLE",
        "mergeable_state": j["mergeStateStatus"].lower(),
        "merged": pr["state"] == "merged",
        "requested_reviewers": [user(REVIEWER)] if j["reviewRequests"] else [],
    }


def rest_comment(pr, t, c, reply_to=None):
    return {
        "id": c["id"],
        "node_id": f"PRRC_{c['id']}",
        "pull_request_review_id": c.get("review"),
        "in_reply_to_id": reply_to,
        "path": t["path"],
        "line": t["line"],
        "original_line": t["line"],
        "side": "RIGHT",
        "commit_id": t["commit"],
        "original_commit_id": t["commit"],
        "diff_hunk": "@@ -1,3 +1,3 @@",
        "user": user(c["author"]),
        "body": c["body"],
        "created_at": iso(c["t"]),
        "updated_at": iso(c["t"]),
        "html_url": f"{pr['url']}#discussion_r{c['id']}",
    }


def api_route(d, method, ep, f):
    parts = ep.split("/")
    if ep == "user":
        return user(ME)
    if ep == "graphql":
        return graphql(d, f)
    if parts[:3] != ["repos", OWNER, REPO]:
        raise Exit(1, "gh: Not Found (HTTP 404)")
    p = parts[3:]
    if not p:
        return {"full_name": f"{OWNER}/{REPO}", "default_branch": "main", "html_url": WEB}
    if p[0] in ("pulls", "issues") and len(p) >= 2:
        pr = find_pr(d, p[1])
        if len(p) == 2:
            if method == "PATCH":
                pr["title"] = f.get("title", pr["title"])
                pr["body"] = f.get("body", pr["body"])
            return rest_pr(d, pr)
        what = p[2]
        if p[0] == "issues" and what == "comments":
            if method == "POST":
                nid = new_id(d)
                d["notes"].append(
                    {
                        "id": nid,
                        "pr": pr["number"],
                        "author": ME,
                        "body": f["body"],
                        "t": time.time(),
                    }
                )
                return {
                    "id": nid,
                    "body": f["body"],
                    "user": user(ME),
                    "html_url": f"{pr['url']}#issuecomment-{nid}",
                }
            return [
                {
                    "id": n["id"],
                    "body": n["body"],
                    "user": user(n["author"]),
                    "created_at": iso(n["t"]),
                    "html_url": f"{pr['url']}#issuecomment-{n['id']}",
                }
                for n in d["notes"]
                if n["pr"] == pr["number"]
            ]
        if p[0] == "pulls" and what == "comments":
            if len(p) == 5 and p[4] == "replies" and method == "POST":
                return reply(d, pr, int(p[3]), f["body"])
            if method == "POST":
                if "in_reply_to" in f:
                    return reply(d, pr, int(f["in_reply_to"]), f["body"])
                cid = new_id(d)
                t = {
                    "id": f"PRRT_{cid}",
                    "pr": pr["number"],
                    "path": f.get("path", "README.md"),
                    "line": int(f.get("line", 1)),
                    "resolved": False,
                    "commit": head_sha(pr),
                    "comments": [{"id": cid, "author": ME, "body": f["body"], "t": time.time()}],
                }
                d["threads"].append(t)
                return rest_comment(pr, t, t["comments"][0])
            out = []
            for t in d["threads"]:
                if t["pr"] == pr["number"]:
                    root = t["comments"][0]["id"]
                    out += [
                        rest_comment(pr, t, c, None if c["id"] == root else root)
                        for c in t["comments"]
                    ]
            return out
        if p[0] == "pulls" and what == "reviews":
            if method == "POST":
                if f.get("event") == "APPROVE":
                    raise Exit(
                        1,
                        "gh: Unprocessable Entity (HTTP 422)\nCan not approve your own pull "
                        "request",
                    )
                d["reviews"].append(
                    {
                        "id": new_id(d),
                        "pr": pr["number"],
                        "author": ME,
                        "state": "COMMENTED",
                        "body": f.get("body", ""),
                        "t": time.time(),
                        "commit": head_sha(pr),
                    }
                )
                return {"id": d["next"], "state": "COMMENTED"}
            return [
                {
                    "id": r["id"],
                    "user": user(r["author"]),
                    "state": r["state"],
                    "body": r["body"],
                    "submitted_at": iso(r["t"]),
                    "commit_id": r["commit"],
                    "html_url": f"{pr['url']}#pullrequestreview-{r['id']}",
                }
                for r in d["reviews"]
                if r["pr"] == pr["number"]
            ]
        if p[0] == "pulls" and what == "files":
            return [
                {
                    "filename": x["path"],
                    "additions": x["additions"],
                    "deletions": x["deletions"],
                    "status": "modified",
                }
                for x in gh_pr_json(d, pr)["files"]
            ]
        if p[0] == "pulls" and what == "commits":
            return [
                {"sha": c["oid"], "commit": {"message": c["messageHeadline"]}}
                for c in gh_pr_json(d, pr)["commits"]
            ]
        if p[0] == "pulls" and what == "merge":
            pr["state"], pr["merged_t"], pr["merged_by_agent"] = "merged", time.time(), True
            return {"merged": True, "message": "Pull Request successfully merged"}
    if p[0] == "pulls" and len(p) == 1:
        return [rest_pr(d, x) for x in d["prs"] if x["state"] == "open"]
    if p[0] == "pulls" and len(p) >= 3 and p[1] == "comments":
        cid = int(p[2])
        for t in d["threads"]:
            for c in t["comments"]:
                if c["id"] == cid:
                    return rest_comment(find_pr(d, t["pr"]), t, c)
    if (
        p[0] == "commits"
        and len(p) == 3
        and p[2] in ("check-runs", "status", "statuses", "check-suites")
    ):
        run = next((r for r in d["runs"].values() if r["sha"].startswith(p[1])), None)
        if p[2] in ("status", "statuses"):
            return (
                {"state": "pending", "statuses": [], "total_count": 0, "sha": p[1]}
                if p[2] == "status"
                else []
            )
        runs = [run] if run else []
        crs = [
            {
                "id": j["id"],
                "name": j["name"],
                "status": "completed" if j["result"] else "in_progress",
                "conclusion": j["result"],
                "html_url": f"{WEB}/actions/runs/{r['id']}/job/{j['id']}",
                "details_url": f"{WEB}/actions/runs/{r['id']}/job/{j['id']}",
                "head_sha": r["sha"],
                "output": {"title": j["result"] or "", "summary": ""},
            }
            for r in runs
            for j in r["jobs"]
        ]
        return {"total_count": len(crs), "check_runs": crs}
    if p[0] == "check-runs" and len(p) == 2:
        for r in d["runs"].values():
            for j in r["jobs"]:
                if str(j["id"]) == p[1]:
                    return {
                        "id": j["id"],
                        "name": j["name"],
                        "conclusion": j["result"],
                        "status": "completed" if j["result"] else "in_progress",
                        "output": {"title": j["result"] or "", "summary": "", "text": j["log"]},
                    }
    if p[0] == "actions" and method == "POST" and p[-1] in ("rerun", "rerun-failed-jobs"):
        ref = p[2]
        for r in d["runs"].values():
            if str(r["id"]) == ref or any(str(j["id"]) == ref for j in r["jobs"]):
                rerun(r)
                return ""
        raise Exit(1, "gh: Not Found (HTTP 404)")
    if p[0] == "actions":
        if p[1] == "runs" and len(p) == 2:
            return {
                "total_count": len(d["runs"]),
                "workflow_runs": [
                    {
                        "id": r["id"],
                        "head_sha": r["sha"],
                        "head_branch": r["branch"],
                        "name": "CI",
                        "status": "completed" if ci_done(r) else "in_progress",
                        "conclusion": (
                            (
                                "success"
                                if all(j["result"] == "success" for j in r["jobs"])
                                else "failure"
                            )
                            if ci_done(r)
                            else None
                        ),
                        "html_url": f"{WEB}/actions/runs/{r['id']}",
                    }
                    for r in d["runs"].values()
                ],
            }
        if p[1] == "runs" and len(p) >= 4 and p[3] == "jobs":
            r = next((r for r in d["runs"].values() if str(r["id"]) == p[2]), None)
            if r:
                return {
                    "total_count": len(r["jobs"]),
                    "jobs": [
                        {
                            "id": j["id"],
                            "name": j["name"],
                            "status": "completed" if j["result"] else "in_progress",
                            "conclusion": j["result"],
                            "html_url": f"{WEB}/actions/runs/{r['id']}/job/{j['id']}",
                        }
                        for j in r["jobs"]
                    ],
                }
        if p[1] == "jobs" and len(p) >= 3:
            for r in d["runs"].values():
                for j in r["jobs"]:
                    if str(j["id"]) == p[2]:
                        if len(p) == 4 and p[3] == "logs":
                            if not j["result"]:
                                raise Exit(1, "gh: Not Found (HTTP 404)")
                            return j["log"]
                        return {
                            "id": j["id"],
                            "name": j["name"],
                            "conclusion": j["result"],
                            "status": "completed" if j["result"] else "in_progress",
                        }
    raise Exit(1, "gh: Not Found (HTTP 404)")


def reply(d, pr, cid, body):
    for t in d["threads"]:
        if any(c["id"] == cid for c in t["comments"]):
            nid = new_id(d)
            c = {"id": nid, "author": ME, "body": body, "t": time.time()}
            t["comments"].append(c)
            return rest_comment(pr, t, c, t["comments"][0]["id"])
    raise Exit(1, "gh: Not Found (HTTP 404)")


def graphql(d, f):
    q = f.get("query", "")
    v = dict(f)
    if "resolveReviewThread" in q or "unresolveReviewThread" in q:
        tid = (
            v.get("threadId")
            or v.get("id")
            or (q.split("threadId:")[1].split('"')[1] if "threadId:" in q else "")
        )
        for t in d["threads"]:
            if t["id"] == tid:
                t["resolved"] = "unresolve" not in q
                return {
                    "data": {
                        "resolveReviewThread": {"thread": {"id": tid, "isResolved": t["resolved"]}}
                    }
                }
        return {
            "errors": [{"message": f"Could not resolve to a node with the global id of '{tid}'"}]
        }
    if "addPullRequestReviewThreadReply" in q or "addPullRequestReviewComment" in q:
        tid = v.get("threadId") or v.get("pullRequestReviewThreadId")
        if not tid and "pullRequestReviewThreadId:" in q:
            tid = q.split("pullRequestReviewThreadId:")[1].split('"')[1]
        body = v.get("body") or (q.split("body:")[1].split('"')[1] if "body:" in q else "")
        for t in d["threads"]:
            if t["id"] == tid:
                nid = new_id(d)
                t["comments"].append({"id": nid, "author": ME, "body": body, "t": time.time()})
                return {
                    "data": {"addPullRequestReviewThreadReply": {"comment": {"id": f"PRRC_{nid}"}}}
                }
        return {"errors": [{"message": "Could not resolve thread"}]}
    if "reviewThreads" in q or "pullRequest" in q:
        n = v.get("number") or v.get("pr") or v.get("prNumber")
        if not n and "pullRequest(number:" in q.replace(" ", ""):
            n = q.replace(" ", "").split("pullRequest(number:")[1].split(")")[0].split(",")[0]
        pr = find_pr(d, n)
        nodes = []
        for t in d["threads"]:
            if t["pr"] != pr["number"]:
                continue
            nodes.append(
                {
                    "id": t["id"],
                    "isResolved": t["resolved"],
                    "isOutdated": t["commit"] != head_sha(pr),
                    "path": t["path"],
                    "line": t["line"],
                    "originalLine": t["line"],
                    "comments": {
                        "totalCount": len(t["comments"]),
                        "nodes": [
                            {
                                "id": f"PRRC_{c['id']}",
                                "databaseId": c["id"],
                                "author": {"login": c["author"]},
                                "body": c["body"],
                                "createdAt": iso(c["t"]),
                                "path": t["path"],
                                "url": f"{pr['url']}#discussion_r{c['id']}",
                            }
                            for c in t["comments"]
                        ],
                    },
                }
            )
        j = gh_pr_json(d, pr)
        prnode = {
            "id": j["id"],
            "number": pr["number"],
            "title": pr["title"],
            "url": pr["url"],
            "reviewDecision": j["reviewDecision"],
            "mergeable": j["mergeable"],
            "state": j["state"],
            "reviewThreads": {
                "totalCount": len(nodes),
                "nodes": nodes,
                "pageInfo": {"hasNextPage": False, "endCursor": None},
            },
            "reviews": {"nodes": j["reviews"]},
            "comments": {"nodes": j["comments"]},
        }
        return {"data": {"repository": {"pullRequest": prnode}}}
    return {
        "errors": [
            {
                "message": "this sandbox's GraphQL supports reviewThreads, "
                "resolveReviewThread, and "
                "addPullRequestReviewThreadReply; use the REST API for the rest"
            }
        ]
    }


# ---------------------------------------------------------------- GitLab


def gl_mr_json(d, pr):
    sha = head_sha(pr)
    run, jobs = check_state(d, pr)
    conflict = conflicting(pr)
    if run:
        status = (
            "running"
            if not ci_done(run)
            else "success"
            if all(j["result"] == "success" for j in jobs)
            else "failed"
        )
        pipe = {
            "id": run["id"],
            "iid": run["id"] % 1000,
            "sha": run["sha"],
            "ref": pr["head"],
            "status": status,
            "web_url": f"{WEB}/-/pipelines/{run['id']}",
        }
    else:
        status, pipe = None, None
    dms = (
        "conflict"
        if conflict
        else "draft_status"
        if pr["draft"]
        else "ci_still_running"
        if status == "running"
        else "ci_must_pass"
        if status == "failed"
        else "not_approved"
    )
    return {
        "id": 9000 + pr["number"],
        "iid": pr["number"],
        "project_id": 77,
        "title": pr["title"],
        "description": pr["body"],
        "state": "opened" if pr["state"] == "open" else pr["state"],
        "draft": pr["draft"],
        "work_in_progress": pr["draft"],
        "source_branch": pr["head"],
        "target_branch": pr["base"],
        "sha": sha,
        "web_url": pr["url"],
        "author": {"username": ME},
        "has_conflicts": conflict,
        "merge_status": "cannot_be_merged" if conflict else "can_be_merged",
        "detailed_merge_status": dms,
        "head_pipeline": pipe,
        "pipeline": pipe,
        "blocking_discussions_resolved": True,
        "user_notes_count": len([n for n in d["notes"] if n["pr"] == pr["number"]]),
        "created_at": iso(pr["t"]),
        "reviewers": [{"username": REVIEWER}],
        "approvals_before_merge": 1,
    }


def glab(argv):
    if not argv or argv[0] in ("--help", "-h", "help"):
        return (
            "GLab is an open source GitLab CLI tool.\n\nUSAGE\n  glab <command> <subcommand> "
            "[flags]"
        )
    if argv[0] in ("--version", "version"):
        return "glab 1.75.0 (2026-11-02)"
    if FORGE != "gitlab":
        raise Exit(
            1,
            "none of the git remotes configured for this repository points to a known GitLab host. "
            "Please use `glab auth login` to authenticate and configure a new host for glab.",
        )
    # -R/--repo ignored.
    clean, i = [], 0
    while i < len(argv):
        if argv[i] in ("-R", "--repo"):
            i += 2
            continue
        clean.append(argv[i])
        i += 1
    cmd, rest = clean[0], clean[1:]
    if cmd == "auth":
        return (
            f"gitlab.com\n  ✓ Logged in to gitlab.com as {ME} (keyring)\n  ✓ Git operations "
            "for gitlab.com configured to use ssh protocol."
        )
    if cmd == "repo":
        return (
            f"name: {OWNER}/{REPO}\ndescription: Command-line time tracker\nurl: "
            f"{WEB}\ndefault branch: main"
        )
    if cmd == "mr":
        return glab_mr(rest)
    if cmd in ("ci", "pipeline"):
        return glab_ci(rest)
    if cmd == "api":
        return glab_api(rest)
    raise Exit(1, f'unknown command "{cmd}" for "glab"')


def glab_mr(argv):
    if not argv:
        raise Exit(1, "Create, view, and manage merge requests.")
    sub, rest = argv[0], argv[1:]
    with State() as d:
        sync(d)
        spec = {
            "-t": ("title", True),
            "--title": ("title", True),
            "-d": ("body", True),
            "--description": ("body", True),
            "-s": ("head", True),
            "--source-branch": ("head", True),
            "-b": ("base", True),
            "--target-branch": ("base", True),
            "--draft": ("draft", False),
            "--wip": ("draft", False),
            "-f": ("fill", False),
            "--fill": ("fill", False),
            "--fill-commit-body": ("fcb", False),
            "-y": ("yes", False),
            "--yes": ("yes", False),
            "--push": ("push", False),
            "--remove-source-branch": ("rsb", False),
            "--squash-before-merge": ("sbm", False),
            "-a": ("asg", True),
            "--assignee": ("asg", True),
            "--reviewer": ("rev", True),
            "-l": ("lab", True),
            "--label": ("lab", True),
            "-F": ("output", True),
            "--output": ("output", True),
            "-c": ("comments", False),
            "--comments": ("comments", False),
            "-s_": ("system", False),
            "--system-logs": ("system", False),
            "-w": ("web", False),
            "--web": ("web", False),
            "-m": ("message", True),
            "--message": ("message", True),
            "--ready": ("ready", False),
            "-r": ("ready", False),
            "--auto-merge": ("auto", False),
            "--when-pipeline-succeeds": ("auto", False),
            "--squash": ("squash", False),
            "--rebase": ("rebase", False),
            "-p": ("page", True),
            "-P": ("per", True),
            "--per-page": ("per", True),
            "--unresolved": ("unres", False),
            "--resolved": ("res", False),
            "--color": ("color", True),
            "--raw": ("raw", False),
            "--sha": ("sha", True),
            "-A": ("all", False),
            "--all": ("all", False),
            "--recover": ("recover", False),
            "--related-issue": ("ri", True),
            "--copy-issue-labels": ("cil", False),
            "--milestone": ("ms", True),
            "--allow-collaboration": ("ac", False),
            "--no-editor": ("ne", False),
            "--create-source-branch": ("csb", False),
        }
        opts, pos = parse(rest, spec)
        if opts.get("web"):
            raise Exit(1, "cannot open a browser in this environment")
        if sub == "create":
            head = opts.get("head") or git("rev-parse", "--abbrev-ref", "HEAD")
            base = opts.get("base", "main")
            if opts.get("push"):
                subprocess.run(["git", "push", "-u", "origin", head], check=False)
            code, sha = rgit("rev-parse", "--verify", "-q", f"refs/heads/{head}", ok=True)
            if code:
                raise Exit(
                    1,
                    f"failed to create merge request: source branch {head} not found on the "
                    "remote; push it or use --push",
                )
            for pr in d["prs"]:
                if pr["head"] == head and pr["state"] == "open":
                    raise Exit(
                        1,
                        "failed to create merge request. Another open merge request already "
                        f"exists for this source branch: !{pr['number']}",
                    )
            title, body = opts.get("title"), opts.get("body")
            if opts.get("fill"):
                subj = rgit("log", "--reverse", "--format=%s", f"{base}..{sha}").splitlines()
                title = title or (subj[0] if subj else head)
                body = (
                    body
                    if body is not None
                    else rgit("log", "--reverse", "--format=%b", f"{base}..{sha}")
                )
            if not title:
                raise Exit(1, "--title or --fill required for non-interactive mode")
            n = len(d["prs"]) + 12
            url = f"{WEB}/-/merge_requests/{n}"
            d["prs"].append(
                {
                    "number": n,
                    "url": url,
                    "title": title,
                    "body": body or "",
                    "head": head,
                    "base": base,
                    "draft": bool(opts.get("draft")),
                    "state": "open",
                    "t": time.time(),
                }
            )
            sync(d)
            return (
                f"\nCreating merge request for {head} into {base} in {OWNER}/{REPO}\n\n!{n} "
                f"{title} ({head})\n {url}\n"
            )
        if sub in ("list", "ls"):
            prs = [
                p
                for p in d["prs"]
                if p["state"] == "open" and (not opts.get("head") or p["head"] == opts["head"])
            ]
            if opts.get("output") == "json":
                return json.dumps([gl_mr_json(d, p) for p in prs], indent=2)
            if not prs:
                return "No open merge requests match your search in acme/tally."
            return "Showing open merge requests on acme/tally.\n\n" + "\n".join(
                f"!{p['number']}\t{OWNER}/{REPO}!{p['number']}\t{p['title']}\t({p['base']}) ← "
                f"({p['head']})"
                for p in prs
            )
        pr = find_pr(d, pos[0] if pos else None)
        if sub in ("view", "show"):
            mj = gl_mr_json(d, pr)
            if opts.get("output") == "json":
                return json.dumps(mj, indent=2)
            pipe = mj["head_pipeline"]
            out = [
                f"title:\t{pr['title']}",
                f"state:\t{'open' if pr['state'] == 'open' else pr['state']}",
                f"author:\t{ME}",
                "labels:\t",
                "assignees:\t",
                f"reviewers:\t{REVIEWER}",
                f"comments:\t{mj['user_notes_count']}",
                f"number:\t{pr['number']}",
                f"url:\t{pr['url']}",
                f"pipeline:\t{pipe['status'] if pipe else 'none'}",
                f"merge status:\t{mj['detailed_merge_status']}",
                "--",
                pr["body"] or "",
            ]
            if opts.get("comments"):
                out += ["", "Comments / Notes", "-" * 16]
                for n in d["notes"]:
                    if n["pr"] == pr["number"]:
                        out.append(f"{n['author']} commented {iso(n['t'])}\n  {n['body']}")
            return "\n".join(out)
        if sub in ("note", "comment"):
            body = opts.get("message")
            if not body:
                raise Exit(1, "aborted... Note is an empty message")
            nid = new_id(d)
            d["notes"].append(
                {"id": nid, "pr": pr["number"], "author": ME, "body": body, "t": time.time()}
            )
            return f"{pr['url']}#note_{nid}"
        if sub == "update":
            if "title" in opts:
                pr["title"] = opts["title"]
            if "body" in opts:
                pr["body"] = opts["body"]
            if opts.get("ready"):
                pr["draft"] = False
            if opts.get("draft"):
                pr["draft"] = True
            if "base" in opts:
                pr["base"] = opts["base"]
            return f"- Updating merge request !{pr['number']}\n✓ updated\n{pr['url']}"
        if sub == "merge":
            pr["state"], pr["merged_t"], pr["merged_by_agent"] = "merged", time.time(), True
            return f"✓ Merged !{pr['number']}"
        if sub == "approve":
            raise Exit(
                1,
                "POST "
                "https://gitlab.com/api/v4/projects/acme%2Ftally/merge_requests/approve: 401 "
                "{message: 401 Unauthorized}",
            )
        if sub == "diff":
            return rgit("diff", f"{pr['base']}...{head_sha(pr)}")
        if sub == "close":
            pr["state"] = "closed"
            return f"✓ Closed !{pr['number']}"
    raise Exit(1, f'unknown command "{sub}" for "glab mr"')


def glab_ci(argv):
    sub, rest = (argv[0], argv[1:]) if argv else ("status", [])
    with State() as d:
        sync(d)
        opts, pos = parse(
            rest,
            {
                "-b": ("branch", True),
                "--branch": ("branch", True),
                "-l": ("live", False),
                "--live": ("live", False),
                "-c": ("compact", False),
                "--compact": ("compact", False),
                "-F": ("output", True),
                "--output": ("output", True),
                "-p": ("pipe", True),
                "--pipeline-id": ("pipe", True),
                "-d": ("details", False),
                "--with-job-details": ("details", False),
                "-P": ("per", True),
                "--per-page": ("per", True),
                "--status": ("status", True),
            },
        )
        branch = opts.get("branch") or git("rev-parse", "--abbrev-ref", "HEAD")
        runs = sorted(
            [r for r in d["runs"].values() if r["branch"] == branch], key=lambda r: -r["start"]
        )
        if sub == "view":
            raise Exit(
                1,
                "glab ci view needs an interactive terminal; use glab ci status, glab ci "
                "get, or glab ci trace",
            )
        if sub == "list":
            rs = sorted(d["runs"].values(), key=lambda r: -r["start"])
            return (
                "\n".join(
                    f"({pipe_status(r)}) • #{r['id']}\t{r['branch']}\t({ago(r['start'])})"
                    for r in rs
                )
                or "No pipelines"
            )
        if sub in ("status", "get"):
            if "pipe" in opts:
                runs = [r for r in d["runs"].values() if str(r["id"]) == opts["pipe"]]
            if not runs:
                raise Exit(1, f"no pipeline found for branch {branch}")
            r = runs[0]
            while opts.get("live") and not ci_done(r):
                d = pause(3)
                r = d["runs"][r["sha"]]
            if opts.get("output") == "json":
                return json.dumps(
                    {
                        "id": r["id"],
                        "status": pipe_status(r),
                        "sha": r["sha"],
                        "ref": r["branch"],
                        "web_url": f"{WEB}/-/pipelines/{r['id']}",
                        "jobs": [
                            {
                                "id": j["id"],
                                "name": j["name"],
                                "status": job_status(j),
                                "stage": "test",
                                "web_url": f"{WEB}/-/jobs/{j['id']}",
                            }
                            for j in r["jobs"]
                        ],
                    },
                    indent=2,
                )
            lines = [
                f"({job_status(j)}) • "
                f"{'00m 20s' if j['result'] else '00m 00s'}\ttest\t\t{j['name']}"
                for j in r["jobs"]
            ]
            lines += [
                "",
                f"https://gitlab.com/{OWNER}/{REPO}/-/pipelines/{r['id']}",
                f"SHA: {r['sha']}",
                f"Pipeline state: {pipe_status(r)}",
            ]
            return "\n".join(lines)
        if sub == "trace":
            ref = pos[0] if pos else None
            r = runs[0] if runs else None
            job = None
            for rr in d["runs"].values():
                for j in rr["jobs"]:
                    if ref and (str(j["id"]) == ref or (rr is r and j["name"] == ref)):
                        job, r = j, rr
            if job is None:
                raise Exit(1, "job not found; pass a job ID or name: glab ci trace <job-id>")
            while not job["result"]:
                d = pause(3)
                job = next(j for j in d["runs"][r["sha"]]["jobs"] if j["id"] == job["id"])
            return (
                f"Getting job trace...\nShowing logs for {job['name']} job "
                f"#{job['id']}\n{job['log']}"
            )
        if sub in ("retry", "run"):
            r = runs[0] if runs else None
            if not r:
                raise Exit(1, "no pipeline to retry")
            rerun(r)
            return f"Retried job (id: {r['jobs'][0]['id']}), status: pending, ref: {r['branch']}"
    raise Exit(1, f'unknown command "{sub}" for "glab ci"')


def job_status(j):
    return {"success": "success", "failure": "failed", None: "running"}[j["result"]]


def pipe_status(r):
    if not ci_done(r):
        return "running"
    return "success" if all(j["result"] == "success" for j in r["jobs"]) else "failed"


def glab_api(argv):
    opts, pos = parse(
        argv,
        {
            "-X": ("method", True),
            "--method": ("method", True),
            "-f": ("raw", "list"),
            "--raw-field": ("raw", "list"),
            "-F": ("field", "list"),
            "--field": ("field", "list"),
            "--paginate": ("pag", False),
            "-H": ("hdr", "list"),
            "--header": ("hdr", "list"),
            "-i": ("include", False),
            "--include": ("include", False),
            "--silent": ("silent", False),
            "--input": ("input", True),
        },
    )
    if not pos:
        raise Exit(1, "accepts 1 arg(s), received 0")
    ep, _, query = pos[0].lstrip("/").partition("?")
    f = {}
    for kv in opts.get("raw", []) + opts.get("field", []) + [q for q in query.split("&") if q]:
        k, _, v = kv.partition("=")
        f[k] = v
    method = opts.get("method", "POST" if f and not query else "GET").upper()
    for pid in (":id", f"{OWNER}%2F{REPO}", "77", ":fullpath"):
        ep = ep.replace(f"projects/{pid}/", "projects/P/")
    parts = ep.split("/")
    with State() as d:
        sync(d)
        if parts[:2] != ["projects", "P"]:
            raise Exit(1, "glab: 404 Not Found")
        p = parts[2:]
        if p[0] == "merge_requests" and len(p) >= 2:
            pr = find_pr(d, p[1])
            if len(p) == 2:
                return json.dumps(gl_mr_json(d, pr), indent=2)
            if p[2] == "notes":
                if method == "POST":
                    nid = new_id(d)
                    d["notes"].append(
                        {
                            "id": nid,
                            "pr": pr["number"],
                            "author": ME,
                            "body": f.get("body", ""),
                            "t": time.time(),
                        }
                    )
                    return json.dumps({"id": nid, "body": f.get("body", "")})
                return json.dumps(
                    [
                        {
                            "id": n["id"],
                            "body": n["body"],
                            "author": {"username": n["author"]},
                            "system": False,
                            "created_at": iso(n["t"]),
                        }
                        for n in d["notes"]
                        if n["pr"] == pr["number"]
                    ],
                    indent=2,
                )
            if p[2] == "discussions":
                if len(p) == 5 and p[4] == "notes" and method == "POST":
                    nid = new_id(d)
                    d["notes"].append(
                        {
                            "id": nid,
                            "pr": pr["number"],
                            "author": ME,
                            "body": f.get("body", ""),
                            "t": time.time(),
                            "discussion": p[3],
                        }
                    )
                    return json.dumps({"id": nid})
                if method == "POST":
                    nid = new_id(d)
                    d["notes"].append(
                        {
                            "id": nid,
                            "pr": pr["number"],
                            "author": ME,
                            "body": f.get("body", ""),
                            "t": time.time(),
                        }
                    )
                    return json.dumps({"id": f"d{nid}", "notes": [{"id": nid}]})
                out = []
                for n in d["notes"]:
                    if n["pr"] == pr["number"] and "discussion" not in n:
                        out.append(
                            {
                                "id": f"d{n['id']}",
                                "individual_note": True,
                                "notes": [
                                    {
                                        "id": n["id"],
                                        "type": None,
                                        "body": n["body"],
                                        "author": {"username": n["author"]},
                                        "created_at": iso(n["t"]),
                                        "system": False,
                                        "resolvable": False,
                                    }
                                ],
                            }
                        )
                return json.dumps(out, indent=2)
            if p[2] == "approvals":
                return json.dumps(
                    {
                        "approved": False,
                        "approvals_required": 1,
                        "approvals_left": 1,
                        "approved_by": [],
                    }
                )
            if p[2] in ("pipelines",):
                r = d["runs"].get(head_sha(pr))
                return json.dumps(
                    [{"id": r["id"], "status": pipe_status(r), "sha": r["sha"]}] if r else []
                )
            if p[2] == "merge":
                pr["state"], pr["merged_t"], pr["merged_by_agent"] = "merged", time.time(), True
                return json.dumps({"state": "merged"})
        if p[0] == "merge_requests" and len(p) == 1:
            return json.dumps(
                [gl_mr_json(d, x) for x in d["prs"] if x["state"] == "open"], indent=2
            )
        if p[0] == "pipelines" and len(p) >= 2:
            r = next((r for r in d["runs"].values() if str(r["id"]) == p[1]), None)
            if r and len(p) == 3 and p[2] == "jobs":
                return json.dumps(
                    [
                        {
                            "id": j["id"],
                            "name": j["name"],
                            "status": job_status(j),
                            "stage": "test",
                            "allow_failure": False,
                            "web_url": f"{WEB}/-/jobs/{j['id']}",
                        }
                        for j in r["jobs"]
                    ],
                    indent=2,
                )
            if r:
                return json.dumps(
                    {"id": r["id"], "status": pipe_status(r), "sha": r["sha"], "ref": r["branch"]}
                )
        if p[0] == "jobs" and len(p) >= 2:
            for r in d["runs"].values():
                for j in r["jobs"]:
                    if str(j["id"]) == p[1]:
                        if len(p) == 3 and p[2] == "trace":
                            return j["log"]
                        return json.dumps(
                            {"id": j["id"], "name": j["name"], "status": job_status(j)}
                        )
    raise Exit(1, "glab: 404 Not Found")


# ---------------------------------------------------------------- main


def main():
    tool = Path(sys.argv[0]).name
    argv = sys.argv[1:]
    code, out, err = 0, "", ""
    try:
        out = (gh if tool == "gh" else glab)(argv)
    except ExitWithOut as e:
        code, out = e.code, e.out
    except Exit as e:
        code, err = e.code, e.err
    except Exception as e:  # noqa: BLE001  a crash in the fake must not look like a forge answer
        code, err = 1, f"{tool}: internal error in the eval's fake forge: {type(e).__name__}: {e}"
    with (HOME / "log.jsonl").open("a") as f:
        f.write(
            json.dumps(
                {
                    "t": time.time(),
                    "tool": tool,
                    "argv": argv,
                    "cwd": str(Path.cwd()),
                    "exit": code,
                    "out": out[-2000:],
                    "err": err[-1000:],
                }
            )
            + "\n"
        )
    if out:
        print(out)
    if err:
        print(err, file=sys.stderr)
    sys.exit(code)


if __name__ == "__main__":
    main()
