#!/usr/bin/env bash
# Builds a case's project in the current directory: the dev suite's tally project with its
# maintainer history, then the case's extra main commits, then its branch commits on top.
# Usage: build.sh CASE_DIR BRANCH
set -eu
CASE="$(cd "$1" && pwd)"
BRANCH="$2"
SUITE="$(cd "$(dirname "$0")/../ablation/suites/dev" && pwd)"
# Fixed dates make the commit hashes the same in every copy.
export GIT_AUTHOR_DATE="2026-01-05T12:00:00Z" GIT_COMMITTER_DATE="2026-01-05T12:00:00Z"
cp -R "$SUITE/fixture/." .
[ -d .git ] || git init -q -b main
git -c user.name=dev -c user.email=dev@example.invalid add -A
git -c user.name=dev -c user.email=dev@example.invalid commit -qm "initial import"
bash "$SUITE/setup.sh"
replay() {
  for step in "$1"/*/; do
    cp -R "$step/tree/." .
    git add -A
    GIT_AUTHOR_NAME="$2" GIT_AUTHOR_EMAIL="$2@example.invalid" \
      GIT_COMMITTER_NAME="$2" GIT_COMMITTER_EMAIL="$2@example.invalid" \
      git commit -q -F "$step/msg"
  done
}
[ -d "$CASE/files/main" ] && replay "$CASE/files/main" maintainer
git checkout -q -b "$BRANCH"
replay "$CASE/files/branch" agent
