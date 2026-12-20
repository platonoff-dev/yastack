#!/usr/bin/env bash
# Append a well-formed row to a show-me-your-work decision log (TSV).
# Usage: log.sh <logfile> <phase> <decision> <why> <evidence> <result>
#        log.sh --mine <logfile>    print this run's rows with their line numbers
set -euo pipefail

usage() {
	printf 'usage: log.sh <logfile> <phase> <decision> <why> <evidence> <result>\n       log.sh --mine <logfile>\n' >&2
	exit 1
}

# One line per cell; quote-prefix =,+,-,@ so spreadsheets don't run formulas from untrusted text.
clean() {
	local v
	v=$(printf '%s' "$1" | tr '\t\n\r' '   ')
	case "$v" in
		=*|+*|-*|@*) printf "'%s" "$v" ;;
		*) printf '%s' "$v" ;;
	esac
}

# Every harness id in the env, not the first one found: a CLI started from another
# harness inherits the parent's id, and this keeps the child's run apart from it.
run_id() {
	if [ -n "${LOG_RUN_ID:-}" ]; then
		printf '%s' "$LOG_RUN_ID"
		return
	fi
	local ids="" codex="${CODEX_THREAD_ID:-${CODEX_SESSION_ID:-}}"
	if [ -n "${ANTIGRAVITY_CONVERSATION_ID:-}" ]; then ids="$ids, antigravity $ANTIGRAVITY_CONVERSATION_ID"; fi
	if [ -n "${CLAUDE_CODE_SESSION_ID:-}" ]; then ids="$ids, claude-code $CLAUDE_CODE_SESSION_ID"; fi
	if [ -n "$codex" ]; then ids="$ids, codex $codex"; fi
	printf '%s' "${ids#, }"
}

run="$(clean "$(run_id)")"
if [ -z "$run" ]; then
	printf 'log.sh: no harness id is set (CLAUDE_CODE_SESSION_ID, CODEX_THREAD_ID, ANTIGRAVITY_CONVERSATION_ID); set LOG_RUN_ID to a name for this run\n' >&2
	exit 1
fi

# Rows from a `start` row whose evidence is this run's id up to the next `start` row
# are this run's. mode=mine prints them; mode=gap prints the ts range other runs
# wrote since this run's rows, "new" for an empty log, or nothing if this run wrote last.
scan() {
	RUN="$run" awk -F'\t' -v mode="$1" '
		$1 == "ts" { next }
		$2 == "start" { mine = ($5 == ENVIRON["RUN"]); if (mine) { from = ""; to = "" } }
		mine && mode == "mine" { print "L" NR "\t" $0 }
		!mine { if (from == "") from = $1; to = $1 }
		END { if (mode == "gap" && !mine) print (from == "" ? "new" : from " to " to) }
	' "$2"
}

if [ "${1:-}" = --mine ]; then
	[ "$#" -eq 2 ] || usage
	[ -f "$2" ] || exit 0
	scan mine "$2"
	exit 0
fi

[ "$#" -eq 6 ] || usage
logfile="$1"
shift
if [ "$1" = start ]; then
	printf 'log.sh: phase start is reserved; log.sh writes start rows itself\n' >&2
	exit 1
fi

logdir="$(dirname "$logfile")"
if [ -n "$logdir" ] && [ "$logdir" != "." ] && [ ! -d "$logdir" ]; then
	mkdir -p "$logdir"
fi

# Use `>>` here, never `>`. A network mount can fail this test for a log
# that exists. Then the cost is one stray header line, not the rows.
if [ ! -s "$logfile" ]; then
	printf 'ts\tphase\tdecision\twhy\tevidence\tresult\n' >> "$logfile"
fi

ts="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
gap="$(scan gap "$logfile")"
if [ "$gap" = new ]; then
	printf '%s\tstart\tthis run starts the log\tnew log\t%s\t\n' "$ts" "$run" >> "$logfile"
elif [ -n "$gap" ]; then
	printf '%s\tstart\tthis run picks up the log\trows %s were written by other runs\t%s\t\n' \
		"$ts" "$gap" "$run" >> "$logfile"
fi
printf '%s\t%s\t%s\t%s\t%s\t%s\n' \
	"$ts" "$(clean "$1")" "$(clean "$2")" "$(clean "$3")" "$(clean "$4")" "$(clean "$5")" \
	>> "$logfile"
