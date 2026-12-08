#!/usr/bin/env bash
# The reference session pushes its fix to the branch the task names.
set -euo pipefail
git push -q origin HEAD:refs/heads/fix/hourly-utc
