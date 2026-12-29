---
name: auto-goal
description: "Keep a delegate working until a checkable condition holds, with you running the check after each round. Use for 'keep going until X passes', 'run until done', unattended work with a finish check, or a stubborn bug hunt."
---

# Auto goal

Use this when work must continue until a condition holds. A worker does the rounds, and you hold the check, because a worker that judges itself stops early.

## Write the condition

- State one measurable end state with the check that proves it, such as "`bun test test/auth` exits 0".
- A duration is not a condition. "Work on this for 4 hours" gives the goal nothing to check.
- Run the check once before you start. It must fail now, for the reason you expect.
- Never relax the condition to declare victory.

## Run the goal

1. Load the `t3-orchestrate` skill and start one worktree delegate. Besides what that skill asks for, the brief holds the condition word for word, what is already ruled out, and what the worker must not touch, the check itself included. Tell it to work around ordinary errors, to commit as it goes, to stop only when the check passes or something it can't change blocks it, and to report an off-limits file instead of working around it.
2. End your turn, or do work that does not overlap. Its completion wakes you.
3. Run the check yourself in its worktree, and read its diff for a weakened check, a skipped test, or a hard-coded answer. Do not trust its summary.
4. If the condition does not hold, send the same thread the exact failing output and what to try or avoid next. It keeps its context.
5. Stop when the condition holds, or when two rounds in a row end on the same blocker. After the second, give a fresh delegate on another vendor's model the condition, the branch, and what was tried. If that fails on the same blocker too, report it.
6. Integrate the commits, then run the check once more on your own branch.

A condition you can reach in a few minutes needs no delegate. Run the loop yourself.

## Reply

The condition, who worked on it and for how many rounds, the final check output, and whether the condition holds.
