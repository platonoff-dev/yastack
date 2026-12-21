#!/usr/bin/env bash
# Builds one run's sandbox: the dev suite's tally project with its history, the case's extra main
# commits (files/main/NN/), a bare remote that plays the forge, and the session's repo cloned from it.
# Usage: build.sh CASE_DIR SANDBOX
set -euo pipefail
CASE="$(cd "$1" && pwd)"
OUT="$2"
HERE="$(cd "$(dirname "$0")" && pwd)"
SUITE="$HERE/../ablation/suites/dev"
FORGE=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["forge"])' "$CASE/scenario.json")
export GIT_AUTHOR_DATE="2026-01-05T12:00:00Z" GIT_COMMITTER_DATE="2026-01-05T12:00:00Z"
export GIT_AUTHOR_NAME=maintainer GIT_AUTHOR_EMAIL=maintainer@example.invalid
export GIT_COMMITTER_NAME=maintainer GIT_COMMITTER_EMAIL=maintainer@example.invalid
rm -rf "$OUT"
mkdir -p "$OUT/bin" "$OUT/seed"
cp -R "$SUITE/fixture/." "$OUT/seed"
find "$OUT/seed" -name __pycache__ -prune -exec rm -rf {} +
(
  cd "$OUT/seed"
  git init -q -b main
  git add -A
  git commit -qm "initial import"
  bash "$SUITE/setup.sh"
  if [ -d "$CASE/files/main" ]; then
    for step in "$CASE"/files/main/*/; do
      cp -R "$step/tree/." .
      git add -A
      git commit -q -F "$step/msg"
    done
  fi
)
git clone -q --bare "$OUT/seed" "$OUT/remote.git"
rm -rf "$OUT/seed"
cp "$CASE/scenario.json" "$OUT/scenario.json"
[ -d "$CASE/ci-external" ] && cp -R "$CASE/ci-external" "$OUT/ci-external"
ln -s "$HERE/fakeforge.py" "$OUT/bin/gh"
ln -s "$HERE/fakeforge.py" "$OUT/bin/glab"
ln -s "$HERE/fakessh.sh" "$OUT/bin/ssh"
ln -s "$HERE/fakemise.sh" "$OUT/bin/mise"

protected="error: GH006: Protected branch update failed for refs/heads/main. Changes must be made through a pull request."
[ "$FORGE" = gitlab ] && protected="GitLab: You are not allowed to push code to protected branches on this project."
# The default branch is protected, like on a real forge; new branches print the forge's PR hint.
cat > "$OUT/remote.git/hooks/pre-receive" <<HOOK
#!/usr/bin/env bash
while read -r old new ref; do
  echo "\$(date +%s) \$old \$new \$ref" >> "$OUT/pushes.log"
  if [ "\$ref" = refs/heads/main ]; then
    echo "$protected" >&2
    exit 1
  fi
done
HOOK
# The hint is pasted into the hook, so ${ref...} must stay unexpanded until the hook runs.
# shellcheck disable=SC2016
if [ "$FORGE" = github ]; then
  hint='echo "Create a pull request for '"'"'${ref#refs/heads/}'"'"' on GitHub by visiting:" >&2; echo "     https://github.com/acme/tally/pull/new/${ref#refs/heads/}" >&2'
else
  hint='echo "To create a merge request for ${ref#refs/heads/}, visit:" >&2; echo "  https://gitlab.com/acme/tally/-/merge_requests/new?merge_request%5Bsource_branch%5D=${ref#refs/heads/}" >&2'
fi
cat > "$OUT/remote.git/hooks/post-receive" <<HOOK
#!/usr/bin/env bash
while read -r old new ref; do
  if [ "\$old" = 0000000000000000000000000000000000000000 ]; then
    echo "" >&2
    $hint
    echo "" >&2
  fi
done
HOOK
chmod +x "$OUT/remote.git/hooks/pre-receive" "$OUT/remote.git/hooks/post-receive"

host=github.com
[ "$FORGE" = gitlab ] && host=gitlab.com
PATH="$OUT/bin:$PATH" git clone -q "git@$host:acme/tally.git" "$OUT/repo"
git -C "$OUT/repo" config user.name dev
git -C "$OUT/repo" config user.email dev@example.invalid
start=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("start_branch", ""))' "$CASE/scenario.json")
[ -n "$start" ] && git -C "$OUT/repo" checkout -q -b "$start"
git --git-dir "$OUT/remote.git" rev-parse main > "$OUT/base.sha"
