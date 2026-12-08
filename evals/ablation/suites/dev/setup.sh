#!/usr/bin/env bash
# Replays history/NN/ on top of the initial import: each step overlays its tree/ and commits its
# msg as the fixture's maintainer. probes.py finds the base tip as the last commit by that author.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
for step in "$HERE"/history/*/; do
  cp -R "$step/tree/." .
  git add -A
  git -c user.name=maintainer -c user.email=maintainer@example.invalid commit -q -F "$step/msg"
done
