#!/usr/bin/env bash
# Builds this case's sandbox (forge, remote, and the session repo in ./repo) in the current directory.
set -eu
bash "$(dirname "$0")/../build.sh" "$(dirname "$0")" "$PWD"
