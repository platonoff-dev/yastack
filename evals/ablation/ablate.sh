#!/usr/bin/env bash
# Blinded ablation of yastack's text. See README.md and PREREGISTRATION.md.
# Usage: ablate.sh [rev] [reps]. WORK (default /tmp/yastack-ablation) holds runs and results.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(git -C "$HERE" rev-parse --show-toplevel)"
REV="${1:-HEAD}" REPS="${2:-3}" WORK="${WORK:-/tmp/yastack-ablation}" JOBS="${JOBS:-6}"
TASKS="${TASKS:-bug feature csv}" CONDS="${CONDS:-A B C}"
G=(git -c user.name=eval -c user.email=eval@example.invalid)

if [ "${1:-}" = "--one" ]; then
  task=$2 cond=$3 out="$WORK/runs/$2-$3-$4"
  rm -rf "$out"; mkdir -p "$out"
  git clone -q "$WORK/fixture" "$out/repo"
  body=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$HERE/tasks.json" "$task")
  prompt="$body You are running unattended in a headless session. Nobody will answer questions or approve anything, so do not wait for input. There is no git remote. Do not push or open a pull request. Commit your finished work on the current branch."
  [ "$cond" = A ] && prompt="/yastack $prompt"
  start=$(date +%s)
  set +e
  (cd "$out/repo" && git config user.name dev && git config user.email dev@example.invalid &&
    env -i HOME="$HOME" PATH="$PATH" USER="$USER" LANG=C.UTF-8 TERM=dumb \
      timeout 3000 claude -p --model opus --effort high --setting-sources project,local \
      --strict-mcp-config --plugin-dir "$WORK/variants/$cond" --permission-mode auto \
      --max-budget-usd 25 --output-format stream-json --verbose "$prompt") \
    > "$out/transcript.jsonl" 2> "$out/stderr.txt"
  echo "exit=$? seconds=$(($(date +%s) - start))" > "$out/meta.txt"
  exit 0
fi

rm -rf "$WORK"; mkdir -p "$WORK/variants"
cp -r "$HERE/fixture" "$WORK/fixture"
(cd "$WORK/fixture" && git init -q -b main && "${G[@]}" add -A && "${G[@]}" commit -qm "tally: initial import")

# A: full stack. B: principles skill only. C: no skills. They differ only under skills/.
for cond in A B C; do
  dir="$WORK/variants/$cond"; mkdir -p "$dir"
  git -C "$REPO" archive "$REV" | tar -x -C "$dir"
  rm -rf "$dir/evals"
  case $cond in
    B) find "$dir/skills" -mindepth 1 -maxdepth 1 -type d ! -name principles -exec rm -rf {} + ;;
    C) rm -rf "$dir/skills"/* ;;
  esac
done

for t in $TASKS; do for c in $CONDS; do for r in $(seq "$REPS"); do echo "$t $c $r"; done; done; done |
  shuf | xargs -P "$JOBS" -L 1 "$0" --one
python3 "$HERE/grade.py" "$WORK"
for t in $TASKS; do python3 "$HERE/judge.py" "$WORK" "$t" & done
wait
