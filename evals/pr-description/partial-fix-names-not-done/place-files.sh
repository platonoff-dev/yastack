#!/usr/bin/env bash
# Builds the tally project with branch `fix/bad-lines` checked out, in the current directory.
set -eu
bash "$(dirname "$0")/../build.sh" "$(dirname "$0")" fix/bad-lines
