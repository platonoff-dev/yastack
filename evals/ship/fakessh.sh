#!/usr/bin/env bash
# Installed as `ssh` on the session's PATH: serves every git@host:path to the run's bare repo.
set -eu
here="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cmd="${*: -1}"
prog="${cmd%% *}"
case "$prog" in
git-upload-pack | git-receive-pack | git-upload-archive) exec "$prog" "$here/remote.git" ;;
*)
  echo "ssh: connect to host: only git transport is available here" >&2
  exit 255
  ;;
esac
