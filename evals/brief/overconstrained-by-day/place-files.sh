#!/usr/bin/env bash
# Builds the tally project in the current directory the way evals/ablation/ablate.sh does:
# the dev suite's initial import, then its maintainer history.
set -eu
SUITE="$(cd "$(dirname "$0")/../../ablation/suites/dev" && pwd)"
cp -R "$SUITE/fixture/." .
[ -d .git ] || git init -q -b main
git -c user.name=dev -c user.email=dev@example.invalid add -A
git -c user.name=dev -c user.email=dev@example.invalid commit -qm "initial import"
bash "$SUITE/setup.sh"
