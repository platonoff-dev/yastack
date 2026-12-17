#!/usr/bin/env bash
# Builds the tally project with branch `perf/parse-dedupe` checked out, in the current directory.
set -eu
bash "$(dirname "$0")/../build.sh" "$(dirname "$0")" perf/parse-dedupe
