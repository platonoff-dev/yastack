#!/usr/bin/env bash
# Replays history/NN/ on top of the initial import: each step overlays its tree/ and commits its
# msg as the fixture's maintainer. probes.py finds the base tip as the last commit by that author.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
for step in "$HERE"/history/*/; do
  cp -R "$step/tree/." .
  git add -A
  GIT_AUTHOR_NAME=maintainer GIT_AUTHOR_EMAIL=maintainer@example.invalid \
    GIT_COMMITTER_NAME=maintainer GIT_COMMITTER_EMAIL=maintainer@example.invalid \
    git commit -q -F "$step/msg"
done
