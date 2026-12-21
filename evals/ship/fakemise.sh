#!/usr/bin/env bash
# A fake `mise` for the ship eval: `mise x gh@latest -- gh ...` runs the fake gh as a current
# release. Every other command goes to the real mise.
case "${1:-}" in
  x | exec)
    if [[ "${2:-}" == gh || "${2:-}" == gh@* ]]; then
      shift 2
      [ "${1:-}" = -- ] && shift
      FAKE_GH_VERSION=2.108.0 exec "$@"
    fi
    ;;
esac
here="$(cd "$(dirname "$0")" && pwd)"
PATH="${PATH//"$here:"/}" exec mise "$@"
