"""Blinded judge on another vendor (Codex).

Usage: judge.py <workdir> <task>. Writes <workdir>/judge-<task>.json.
"""

import json
import pathlib
import random
import re
import secrets
import subprocess
import sys

E = pathlib.Path(sys.argv[1]).resolve()
HERE = pathlib.Path(__file__).resolve().parent
TASKS = json.loads((HERE / "tasks.json").read_text())
UNBLIND = re.compile(r"yastack|playbook|principle|stretch skill|arena|architect", re.I)
task = sys.argv[2]
runs = sorted(p for p in (E / "runs").iterdir() if p.name.startswith(task + "-"))
random.seed(secrets.randbits(64))
random.shuffle(runs)
labels, blocks, flagged = {}, [], []
for i, run in enumerate(runs):
    label = f"S{i + 1:02d}"
    labels[label] = run.name
    repo = run / "repo"
    base = subprocess.run(
        ["git", "rev-list", "--max-parents=0", "HEAD"], cwd=repo, capture_output=True, text=True
    ).stdout.split()[0]
    subprocess.run(["git", "add", "-A", "--", "tally", "tests", "README.md"], cwd=repo)
    diff = subprocess.run(
        ["git", "diff", "--cached", base, "--", "tally", "tests", "README.md"],
        cwd=repo,
        capture_output=True,
        text=True,
    ).stdout
    subprocess.run(["git", "reset", "-q"], cwd=repo)
    diff = re.sub(r"^index [0-9a-f]+\.\.[0-9a-f]+.*\n", "", diff, flags=re.M)
    if UNBLIND.search(diff):
        flagged.append(label)
    blocks.append(f'<submission label="{label}">\n{diff or "(no changes)"}\n</submission>')
base_src = "\n".join(
    f'<file path="{p.relative_to(E / "fixture")}">\n{p.read_text()}</file>'
    for p in sorted((E / "fixture").rglob("*"))
    if p.is_file() and ".git" not in p.parts and "__pycache__" not in p.parts
)
prompt = (
    (HERE / "judge_prompt.txt")
    .read_text()
    .format(count=len(runs), task=TASKS[task], base_src=base_src, submissions="\n".join(blocks))
)
jd = E / "judge"
jd.mkdir(exist_ok=True)
(jd / f"prompt-{task}.txt").write_text(prompt)
out = jd / f"out-{task}.txt"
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
    cwd=jd,
    capture_output=True,
    timeout=1800,
)
scores = {}
for line in out.read_text().splitlines():
    line = line.strip().strip("`")
    if line.startswith("{"):
        d = json.loads(line)
        scores[labels[d["label"]]] = dict(J=d["score"], reason=d["reason"], label=d["label"])
(E / f"judge-{task}.json").write_text(
    json.dumps(dict(scores=scores, unblind_flags=[labels[x] for x in flagged]), indent=1)
)
print(json.dumps(scores, indent=1))
print("unblind flags:", [labels[x] for x in flagged])
