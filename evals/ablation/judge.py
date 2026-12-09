"""Blinded judge on another vendor (Codex), one call per run, absolute rather than batch-relative.

Usage: judge.py <workdir> [run ...]. grade.py calls judge_runs() itself.

Each run is judged alone against the task, the base source, and one reference solution, so scores
from different batches are comparable. A successful verdict is cached in <run>/judge.json and
never re-requested; delete that file to judge again. Unparseable output is retried once, then the
run gets J = null and a judge error, and grade.py excludes it.
"""

import concurrent.futures
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
UNBLIND = re.compile(r"yastack|playbook|principle|stretch skill|arena|architect", re.I)
JOBS = 6


def git(*a, cwd, env=None):
    return subprocess.run(
        ["git", *a], cwd=cwd, capture_output=True, text=True, env=env, check=False
    ).stdout


def strip_index(diff):
    return re.sub(r"^index [0-9a-f]+\.\.[0-9a-f]+.*\n", "", diff, flags=re.M)


def staged_diff(repo, base, allowed):
    """Diff of allowed paths, tracked and untracked, against base, without touching the index."""
    with tempfile.TemporaryDirectory() as d:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(d) / "index"))
        git("read-tree", "HEAD", cwd=repo, env=env)
        for path in allowed:
            git("add", "-A", "--", path, cwd=repo, env=env)
        return strip_index(git("diff", "--cached", base, "--", *allowed, cwd=repo, env=env))


def base_source(repo, base):
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(f"git archive {base} | tar -x -C {d}", shell=True, cwd=repo, check=True)
        root = pathlib.Path(d)
        return "\n".join(
            f'<file path="{p.relative_to(root)}">\n{p.read_text(errors="replace")}</file>'
            for p in sorted(root.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts
        )


def reference_diff(repo, base, suite, task, allowed):
    ref = suite / "reference" / task
    if not ref.is_dir():
        return "(no reference solution available)"
    with tempfile.TemporaryDirectory() as d:
        root = pathlib.Path(d) / "r"
        git("clone", "-q", "--no-checkout", str(repo), str(root), cwd=d)
        git("checkout", "-q", base, cwd=root)
        shutil.copytree(ref, root, dirs_exist_ok=True)
        return staged_diff(root, base, allowed) or "(no changes)"


def build_prompt(run, suite, cfg, spec):
    meta = json.loads((run / "meta.json").read_text())
    repo, base, task = run / "repo", meta["base"], meta["task"]
    diff = staged_diff(repo, base, cfg["allowed"])
    final = (run / "final.txt").read_text() if (run / "final.txt").exists() else ""
    code_change = spec.get("code_change", True)
    submission = diff or "(no changes)"
    if not code_change:
        submission = f"<final_message>\n{final}\n</final_message>\n<diff>\n{submission}\n</diff>"
    unblind = bool(UNBLIND.search(diff) or (not code_change and UNBLIND.search(final)))
    prompt = (
        (HERE / "judge_prompt.txt")
        .read_text()
        .format(
            task=spec["prompt"],
            kind="a code change (a diff)" if code_change else "a final message plus any diff",
            base_src=base_source(repo, base),
            reference=reference_diff(repo, base, suite, task, cfg["allowed"]),
            submission=submission,
        )
    )
    return prompt, unblind


def parse(text):
    for m in reversed(list(re.finditer(r"\{[^{}]*\}", text or ""))):
        try:
            d = json.loads(m[0])
        except ValueError:
            continue
        if d.get("score") in (0, 1, 2):
            return d
    return None


def codex(prompt, out):
    with tempfile.TemporaryDirectory() as cwd:
        try:
            subprocess.run(
                [
                    "codex",
                    "exec",
                    "--ephemeral",
                    "--skip-git-repo-check",
                    "--color",
                    "never",
                    "-s",
                    "read-only",
                    "-c",
                    'model_reasoning_effort="high"',
                    "-o",
                    str(out),
                    "-",
                ],
                input=prompt,
                text=True,
                cwd=cwd,
                capture_output=True,
                timeout=1800,
            )
        except subprocess.TimeoutExpired:
            return ""
    return out.read_text() if out.exists() else ""


def judge_run(run, suite, cfg, spec):
    cache = run / "judge.json"
    if cache.exists():
        cached = json.loads(cache.read_text())
        if cached.get("J") is not None:
            return cached
    try:
        prompt, unblind = build_prompt(run, suite, cfg, spec)
    except Exception as e:
        return dict(J=None, reason=None, unblind=None, attempts=0, error=f"prompt: {e!r}")
    (run / "judge-prompt.txt").write_text(prompt)
    verdict, raw = None, []
    for attempt in range(2):
        out = run / f"judge-out-{attempt}.txt"
        out.unlink(missing_ok=True)
        raw.append(codex(prompt, out))
        verdict = parse(raw[-1])
        if verdict:
            break
    result = dict(
        J=verdict["score"] if verdict else None,
        reason=verdict.get("reason") if verdict else None,
        unblind=unblind,
        attempts=len(raw),
        error=None if verdict else "unparseable judge output: " + (raw[-1] or "(empty)")[-300:],
    )
    cache.write_text(json.dumps(result, indent=1))
    return result


def judge_runs(work, runs):
    meta = json.loads((work / "meta.json").read_text())
    suite = pathlib.Path(meta["suite"])
    cfg = json.loads((suite / "suite.json").read_text())
    tasks = json.loads((suite / "tasks.json").read_text())

    def one(run):
        task = json.loads((run / "meta.json").read_text())["task"]
        spec = tasks[task] if isinstance(tasks[task], dict) else {"prompt": tasks[task]}
        return run.name, judge_run(run, suite, cfg, spec)

    with concurrent.futures.ThreadPoolExecutor(JOBS) as ex:
        return dict(ex.map(one, runs))


if __name__ == "__main__":
    work = pathlib.Path(sys.argv[1]).resolve()
    names = sys.argv[2:] or [r.name for r in sorted((work / "runs").iterdir())]
    out = judge_runs(work, [work / "runs" / n for n in names])
    print(json.dumps(out, indent=1))
