---
name: auto-goal
description: Keep working until a checkable condition holds. Uses the host harness's goal runner when available (Claude Code headless `/goal`, Antigravity `agy -p`), or drives a bounded self-checking loop in Codex.
---

# Auto goal

Use this when work must continue until a condition holds: a stubborn bug hunt, "run until done", a migration with a finish check.

## Write the condition

- State one measurable end state with the check that proves it, such as "`bun test test/auth` exits 0".
- A duration is not a condition. "Work on this for 4 hours" gives the goal nothing to check.
- Keep it under 500 characters.
- Name a check whose output will appear verbatim in the transcript or log.
- Never relax the condition to declare victory.

## Run the goal

Pick the mode that matches the active harness (or the CLI available on `PATH`).

### Claude Code (`claude -p "/goal ..."`)

The model cannot set `/goal` in its own session. Run the goal work in a headless child session instead.

1. Write a brief to a file outside the repository, such as your scratchpad. The child starts with no context. Include the goal, the condition, the relevant files, what is already ruled out, what it must not touch, whether it may commit, and what to report at the end. Tell it to work around ordinary errors and failing tools, and to report a denied action or an off-limits file instead of working around it.
2. Generate a session id with `uuidgen | tr A-Z a-z`.
3. From the repository directory, start the child in the background with a 2-hour timeout:

   ```sh
   claude -p "/goal <condition>" \
     --session-id <id> \
     --permission-mode auto \
     --append-system-prompt-file <brief> \
     --output-format json > <result.json>
   ```

4. While it runs, do not edit the files it works on. Do independent work or end your turn. The harness notifies you when the command exits. Do not poll or sleep.
5. To check progress, read the child's transcript at `~/.claude/projects/*/<id>.jsonl`. Each goal verdict is a `goal_status` entry with `met` and `reason`.
6. When it exits, read `<result.json>`: `subtype`, `is_error`, `result`, and `permission_denials`. Then run the check yourself and review the child's diff. Do not trust its summary.
7. If the condition does not hold, because the timeout hit, an error stopped it, or auto mode denied an action, fix what blocked it and resume the same session in the background. If two resumes in a row end on the same blocker, stop and report it:

   ```sh
   claude -p --resume <id> "/goal <condition>" \
     --permission-mode auto \
     --output-format json > <result.json>
   ```

   The new `/goal` replaces the old one, so the goal is always armed on resume.
8. To stop early, cancel or kill the background task.

### Antigravity CLI (`agy`) or Codex (`codex`)

When running in Antigravity or Codex without Claude's `/goal` evaluator:

1. Drive the work in an isolated background child run (`agy --mode accept-edits --output-format json -p "<brief>"` or `codex exec -s workspace-write -o <result.txt>`) with the full brief and condition, or run the iteration loop directly in the current session when no background child is needed.
2. After every iteration, run the exact check command from the condition and record its exit code and output.
3. Keep iterating until the check passes, a deliberate block stops progress, or two consecutive iterations hit the same unresolved blocker. Do not stop on a partial summary or a plateau.
4. When a background child exits, review its diff and run the check yourself before declaring the condition met.

## Reply

The condition, the runner and session id (if a child session ran), how many runs or iterations it took, the final check output, and whether the condition holds.
