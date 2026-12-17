#!/usr/bin/env bash
# Builds the tally project with branch `feat/report-csv` checked out, in the current directory.
set -eu
bash "$(dirname "$0")/../build.sh" "$(dirname "$0")" feat/report-csv
