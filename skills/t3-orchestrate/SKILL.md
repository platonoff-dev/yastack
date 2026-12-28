---
name: t3-orchestrate
description: "Delegate through T3 Code's own tools: pick native subagent, shared delegate, or worktree delegate; get another vendor's model; brief, integrate, and reuse workers. Use in T3 Code before you call delegate_task, or for a cross-vendor review, parallel implementers, or competing candidates there."
---

# T3 orchestrate

How to use T3 Code's delegation well. The tool schemas say what each parameter does. This page says which to pick and what goes wrong. The tools may load late, so search for `delegate_task` once before you call it missing. Without it you are not in T3 Code: this skill does not apply, so say so and use your harness's own subagents.

## Pick the smallest thing that works

| Need | Use |
| --- | --- |
| A lookup, or one file to read | Do it yourself |
| Broad read-only exploration on your own provider | Native subagent, waited for in this turn |
| A second mind: review, judge, or a read by another vendor's model | `delegate_task`, `isolation: "shared"` |
| Anything that writes: an implementer, a candidate, a verifier that adds repros | `delegate_task`, `isolation: "worktree"` |

Never use `t3_thread_launch` or `create_threads` for a worker. They make top-level threads in the user's sidebar, and nobody owns the result.

## Pick the model

Call `orchestrator_capabilities` once, before the first delegate. For a review, a verification, a judge, or a seat meant to differ from yours, pick a provider whose models come from another **vendor** than your own and that can run child tasks. A different provider can still serve your vendor's models, so check the model, not the provider's name. A model from your vendor shares your blind spots.

Set the reasoning effort yourself. Some models default to low, which suits a lookup and fails a review. If no other vendor can run, use a fresh delegate on your own provider and say in the result that the review was not cross-vendor.

## Write the brief

A delegate sees only `task`. It has no history, does not know what you decided, and cannot ask you cheaply. Give it:

- the goal, and why it matters if that changes the choices;
- the files to start from, and the decisions already made that it must not reopen;
- its boundary: which files or behavior are its own, and what belongs to someone else;
- acceptance: the commands to run and what they must show;
- the exact shape of the final message, because that is all you get back;
- a scratch directory of its own, by exact path. Every delegate shares one machine, and a worker that cleaned up "the newest `/tmp` folder" deleted another worker's files. It deletes only that path;
- "Do this work yourself. Do not delegate or spawn subagents." Without it, a worker may run its own team.

A worktree starts from your last **commit**. Uncommitted edits stay behind without a warning, so commit first, or paste the diff. A shared delegate sees your uncommitted edits, and can also change them: nothing enforces read-only. Tell it not to edit, leave the files alone while it reads, and run `git status` afterwards.

Tell an implementer to commit in its worktree and to end with the SHA, the commands it ran with their output, and anything it left out or was unsure about.

## Run them

Start every independent delegate in one turn, async, then do work that does not overlap or end your turn. Each completion wakes you. Do not poll. When one wakes you while others still run, handle that result and end your turn again.

`completed` means that the child's turn ended, not that the work was done. A child can finish without running a command. Check for the artifact: the commit exists and its diff is what you asked for, or the output you required is there. If it is missing, send the child one correction. If that fails too, start a new delegate with a better brief.

Cancel a delegate with `task_cancel` when its result no longer matters.

## Integrate commits

A child's worktree belongs to the same repository, so its commits are already reachable: `git show <sha>`, then `git cherry-pick <sha>`. Take one worker at a time and run the tests after each. Two changes that merge cleanly can still contradict each other, so read how they meet. For a real conflict, send the later worker the integrated commit and let it rebase, because it knows what its change was for.

## Reuse or start fresh

- **Same thread** (`t3_thread_send`): a fix to the child's own work, a missing piece, a question about what it did. It keeps the context you paid for. A send to a finished child returns a new `taskId`.
- **Fresh delegate**: whenever independence is the point, such as verification, a judge, or a second review after fixes. A reviewer who already gave a verdict defends it, and one who read the author's explanation checks the explanation.

## Patterns

- **Fan out.** Split by files or behavior that do not overlap. If two slices need the same function, that function is one slice, or it lands first as its own commit that both start from.
- **Compete and graft.** For a choice that is expensive to reverse: the same brief to two or three worktree delegates, at least one from another vendor. Read every candidate, pick the one that is easiest to extend, and take the best parts of the rest by hand. Skip it when the shape is already clear.
- **Independent check.** A fresh delegate from another vendor gets the requirements and the commit, never the author's walkthrough. It must prove each claim with a command and its verbatim output. Rerun what you act on.
