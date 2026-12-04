#!/usr/bin/env bash
# Install or update the yastack plugin in every supported harness found on PATH
# (Claude Code, Antigravity CLI, Codex CLI).
#
# Usage:
#   ./scripts/install.sh [--pull] [--dir PATH] [--allow-worktree]
#   curl -fsSL https://raw.githubusercontent.com/platonoff-dev/yastack/main/scripts/install.sh | bash

set -euo pipefail

REPO_URL="${YASTACK_REPO_URL:-https://github.com/platonoff-dev/yastack.git}"
DEFAULT_DIR="${YASTACK_DIR:-$HOME/.local/share/yastack}"

PULL=0
ALLOW_WORKTREE=0
EXPLICIT_DIR=""

usage() {
  cat <<'EOF'
Usage: install.sh [--pull] [--dir PATH] [--allow-worktree]

Install or update yastack for every installed provider CLI (claude, agy, codex).

Options:
  --pull            Run `git pull --ff-only` on the checkout before syncing.
  --dir PATH        Use PATH as the yastack checkout (default: repo root if run
                    from a checkout, otherwise $YASTACK_DIR or ~/.local/share/yastack).
  --allow-worktree  Allow registering a linked git worktree as the plugin source.
  -h, --help        Show this help.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --pull)
      PULL=1
      shift
      ;;
    --dir)
      [[ $# -ge 2 ]] || { echo "error: --dir requires a path" >&2; exit 2; }
      EXPLICIT_DIR="$2"
      shift 2
      ;;
    --allow-worktree)
      ALLOW_WORKTREE=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "error: unknown argument: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

is_yastack_dir() {
  [[ -f "$1/.claude-plugin/plugin.json" && -f "$1/.antigravity-plugin/plugin.json" && -f "$1/.codex-plugin/plugin.json" ]]
}

is_linked_worktree() {
  local dir="$1"
  git -C "$dir" rev-parse --git-dir >/dev/null 2>&1 || return 1
  local git_dir common_dir
  git_dir="$(cd "$dir" && cd "$(git rev-parse --git-dir)" && pwd -P)"
  common_dir="$(cd "$dir" && cd "$(git rev-parse --git-common-dir)" && pwd -P)"
  [[ "$git_dir" != "$common_dir" ]]
}

REPO=""
if [[ -n "$EXPLICIT_DIR" ]]; then
  REPO="$EXPLICIT_DIR"
elif [[ -n "${YASTACK_DIR:-}" ]]; then
  REPO="$YASTACK_DIR"
  PULL=1
else
  script_path="${BASH_SOURCE[0]:-}"
  if [[ -n "$script_path" && -f "$script_path" ]]; then
    candidate="$(cd "$(dirname "$script_path")/.." && pwd -P)"
    if is_yastack_dir "$candidate"; then
      REPO="$candidate"
    fi
  fi
  if [[ -z "$REPO" ]]; then
    # Piped / standalone mode (e.g. `curl ... | bash`): manage a clone at DEFAULT_DIR.
    REPO="$DEFAULT_DIR"
    PULL=1
  fi
fi

if [[ ! -d "$REPO" ]]; then
  echo "Cloning yastack into $REPO..."
  mkdir -p "$(dirname "$REPO")"
  git clone --quiet "$REPO_URL" "$REPO"
elif [[ "$PULL" -eq 1 && -e "$REPO/.git" ]]; then
  echo "Updating $REPO..."
  git -C "$REPO" pull --ff-only
fi

REPO="$(cd "$REPO" && pwd -P)"

if ! is_yastack_dir "$REPO"; then
  echo "error: $REPO does not look like a yastack checkout (missing plugin manifests)" >&2
  exit 1
fi

if [[ "$ALLOW_WORKTREE" -eq 0 ]] && is_linked_worktree "$REPO"; then
  echo "error: $REPO is a linked git worktree." >&2
  echo "Installing from a worktree breaks plugins once the worktree is removed." >&2
  echo "Run from your main checkout, pass --dir PATH, or override with --allow-worktree." >&2
  exit 1
fi

sync_claude() {
  claude plugin marketplace add "$REPO"
  claude plugin install yastack@yastack
  claude plugin update yastack@yastack
}

sync_agy() {
  agy plugin install "$REPO"
}

sync_codex() {
  local out
  if ! out="$(codex plugin marketplace add "$REPO" 2>&1)"; then
    if [[ "$out" == *"already added from a different source"* ]]; then
      codex plugin marketplace remove yastack
      codex plugin marketplace add "$REPO"
    else
      printf '%s\n' "$out" >&2
      return 1
    fi
  else
    printf '%s\n' "$out"
  fi
  codex plugin add yastack@yastack
}

REV=""
if git -C "$REPO" rev-parse --short HEAD >/dev/null 2>&1; then
  REV=" ($(git -C "$REPO" rev-parse --short HEAD))"
fi
echo "Syncing yastack from $REPO$REV"

synced=()
skipped=()
failed=()

for provider in claude agy codex; do
  if ! command -v "$provider" >/dev/null 2>&1; then
    skipped+=("$provider")
    continue
  fi
  echo ""
  echo "==> $provider"
  if "sync_$provider"; then
    synced+=("$provider")
  else
    failed+=("$provider")
  fi
done

echo ""
echo "Summary:"
echo "  source:  $REPO$REV"
echo "  synced:  ${synced[*]:-none}"
echo "  skipped: ${skipped[*]:-none} (not on PATH)"
if [[ ${#failed[@]} -gt 0 ]]; then
  echo "  failed:  ${failed[*]}" >&2
  exit 1
fi
if [[ ${#synced[@]} -eq 0 ]]; then
  echo "error: none of claude, agy, or codex were found on PATH" >&2
  exit 1
fi
