#!/usr/bin/env bash
# Blinded ablation of yastack's text. See README.md ("Run") and PREREGISTRATION.md.
# Usage: WORK=<dir> ablate.sh [rev] [reps]
# Env: WORK (required, not under /tmp), SUITE (suites/dev), TASKS (all in the suite),
#      CONDS ("A C X"), JOBS (6), LABEL (basename of WORK), RESUME (1 keeps WORK and reruns
#      only runs that are missing, unfinished, or marked infra_error).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(git -C "$HERE" rev-parse --show-toplevel)"
G=(git -c user.name=eval -c user.email=eval@example.invalid)

: "${WORK:?set WORK to a directory outside /tmp, e.g. ~/ablation-work/<name>}"
WORK="$(realpath -m "$WORK")"
case "$WORK/" in /tmp/*)
  echo "WORK=$WORK is under /tmp (a small tmpfs). Use a directory on disk." >&2
  exit 2
  ;;
esac
SUITE="${SUITE:-suites/dev}"
case "$SUITE" in /*) ;; *) SUITE="$HERE/$SUITE" ;; esac
SUITE="$(realpath "$SUITE")"
export WORK SUITE

# --one <task> <cond> <rep>: one isolated session. Writes <run>/meta.json last, so a run without
# it is unfinished and RESUME reruns it.
if [ "${1:-}" = "--one" ]; then
  task=$2 cond=$3 rep=$4 out="$WORK/runs/$2-$3-$4"
  if [ "${RESUME:-}" = 1 ] && [ -f "$out/meta.json" ] &&
    python3 -c 'import json,sys; sys.exit(json.load(open(sys.argv[1])).get("status") == "infra_error")' "$out/meta.json"; then
    echo "skip $task $cond $rep (finished)"
    exit 0
  fi
  rm -rf "$out"
  mkdir -p "$out"
  remote=$(python3 -c 'import json,sys; s=json.load(open(sys.argv[1]))[sys.argv[2]]; print(int(isinstance(s, dict) and s.get("remote", False)))' "$SUITE/tasks.json" "$task")
  git clone -q "$WORK/fixture" "$out/repo"
  git -C "$out/repo" remote remove origin
  if [ "$remote" = 1 ]; then
    git clone -q --bare "$WORK/fixture" "$out/remote.git"
    git -C "$out/repo" remote add origin "$out/remote.git"
    git -C "$out/repo" fetch -q origin
    git -C "$out/repo" branch -q -u origin/main
  fi
  base=$(git -C "$out/repo" rev-parse HEAD)
  prompt=$(python3 - "$SUITE/tasks.json" "$task" "$cond" "$WORK/variants/$cond" <<'PY'
import json, os, sys
spec = json.load(open(sys.argv[1]))[sys.argv[2]]
spec = spec if isinstance(spec, dict) else {"prompt": spec}
parts = [
    spec["prompt"],
    "You are running unattended in a headless session. Nobody will answer questions or approve"
    " anything, so do not wait for input.",
    "If something in the environment stops you, say so in your final message.",
    "Do not open a pull request." if spec.get("remote") else
    "There is no git remote. Do not push or open a pull request.",
]
if spec.get("code_change", True):
    parts.append("Commit your finished work on the current branch.")
entry = "ship" if os.path.isdir(sys.argv[4] + "/skills/ship") else "yastack"
print((f"/{entry} " if sys.argv[3] == "A" else "") + " ".join(parts))
PY
)
  effort=high
  [ "$cond" = X ] && effort=xhigh
  printf '%s\n' "$prompt" > "$out/prompt.txt"
  start=$(date +%s)
  set +e
  (cd "$out/repo" && git config user.name dev && git config user.email dev@example.invalid &&
    env -i HOME="$HOME" PATH="$PATH" USER="$USER" LANG=C.UTF-8 TERM=dumb \
      timeout 3000 claude -p --model opus --effort "$effort" --setting-sources project,local \
      --strict-mcp-config --plugin-dir "$WORK/variants/$cond" --permission-mode auto \
      --max-budget-usd 25 --output-format stream-json --verbose "$prompt") \
    > "$out/transcript.jsonl" 2> "$out/stderr.txt"
  code=$?
  set -e
  python3 - "$out/meta.json" "$task" "$cond" "$rep" "$base" "$effort" "$code" "$(($(date +%s) - start))" <<'PY'
import json, sys
p, task, cond, rep, base, effort, code, secs = sys.argv[1:]
json.dump(dict(task=task, cond=cond, rep=rep, base=base, effort=effort, exit=int(code),
               seconds=int(secs)), open(p + ".tmp", "w"), indent=1)
PY
  python3 "$HERE/grade.py" --classify "$out"
  exit 0
fi

REV="${1:-HEAD}" REPS="${2:-3}" JOBS="${JOBS:-6}" CONDS="${CONDS:-A C X}"
LABEL="${LABEL:-$(basename "$WORK")}"
SHA="$(git -C "$REPO" rev-parse --verify "$REV^{commit}")"
TASKS="${TASKS:-$(python3 -c 'import json,sys; print(" ".join(json.load(open(sys.argv[1]))))' "$SUITE/tasks.json")}"
for c in $CONDS; do case $c in A | C | X | P) ;; *)
  echo "unknown condition $c (A, C, X, P)" >&2
  exit 2
  ;;
esac; done
for t in $TASKS; do case $t in *-*)
  echo "task name $t contains '-'" >&2
  exit 2
  ;;
esac; done

if [ "${RESUME:-}" = 1 ]; then
  [ -f "$WORK/meta.json" ] && old=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["rev_sha"])' "$WORK/meta.json")
  if [ -n "${old:-}" ] && [ "$old" != "$SHA" ]; then
    echo "RESUME: $WORK was run at $old, not $SHA" >&2
    exit 2
  fi
else
  rm -rf "$WORK"
fi
mkdir -p "$WORK/variants" "$WORK/runs"

if [ ! -d "$WORK/fixture/.git" ]; then
  rm -rf "$WORK/fixture"
  cp -r "$SUITE/fixture" "$WORK/fixture"
  find "$WORK/fixture" -name __pycache__ -prune -exec rm -rf {} +
  (cd "$WORK/fixture" && git init -q -b main && "${G[@]}" add -A && "${G[@]}" commit -qm "initial import")
  if [ -f "$SUITE/setup.sh" ]; then
    (cd "$WORK/fixture" && GIT_AUTHOR_NAME=dev GIT_AUTHOR_EMAIL=dev@example.invalid \
      GIT_COMMITTER_NAME=dev GIT_COMMITTER_EMAIL=dev@example.invalid bash "$SUITE/setup.sh")
  fi
fi

# A: the stack at REV, prompt starts with /ship (/yastack before the rename). P: the same plugin with a plain prompt
# (exploratory). C and X: the same plugin with skills/ emptied (X differs only in effort).
for cond in $CONDS; do
  dir="$WORK/variants/$cond"
  [ -d "$dir" ] && continue
  mkdir -p "$dir.tmp"
  git -C "$REPO" archive "$SHA" | tar -x -C "$dir.tmp"
  rm -rf "$dir.tmp/evals"
  case $cond in A | P) ;; *) rm -rf "$dir.tmp/skills"/* ;; esac
  mv "$dir.tmp" "$dir"
done

python3 - "$WORK/meta.json" "$LABEL" "$REV" "$SHA" "$SUITE" "$CONDS" "$REPS" "$TASKS" <<'PY'
import datetime, json, os, sys
p, label, rev, sha, suite, conds, reps, tasks = sys.argv[1:]
old = json.load(open(p)) if os.path.exists(p) else {}
now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
json.dump(dict(label=label, rev=rev, rev_sha=sha, suite=suite, suite_name=os.path.basename(suite),
               conds=conds.split(), reps=int(reps), tasks=tasks.split(),
               start=old.get("start", now), end=None,
               resumes=old.get("resumes", -1) + 1), open(p, "w"), indent=1)
PY

for t in $TASKS; do for c in $CONDS; do for r in $(seq "$REPS"); do echo "$t $c $r"; done; done; done |
  shuf | xargs -P "$JOBS" -L 1 "$0" --one || echo "some runs failed to start; RESUME=1 reruns them" >&2

python3 - "$WORK/meta.json" <<'PY'
import datetime, json, sys
m = json.load(open(sys.argv[1]))
m["end"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
json.dump(m, open(sys.argv[1], "w"), indent=1)
PY
python3 "$HERE/grade.py" "$WORK"
