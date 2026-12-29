---
name: arena
description: "Run N parallel candidates at one task, pick a base, graft in the best of the rest. Use for /arena, 'arena this', or when one attempt might lock in the wrong shape."
---

# Arena

List the phases (Frame, Fan out, Cross-judge, Pick, Graft, Verify) before launching anything.

Before Phase A, load the `t3-orchestrate` skill, which covers how to start, brief, and collect delegates, and the `principles` skill. Then read in full every principle this skill names.

## Phase A: Frame

Every candidate gets the same prompt, so the prompt is the contract.

1. State the artifact each candidate is producing.
2. Derive the rubric, 3-6 concrete gradeable criteria for what success looks like on *this* task. It is the picker's tool in Phase D. Candidates only see the task.
3. Run three candidates by default, never fewer than two. Add more when the arena covers several design directions. At least one runs on another vendor's model.
4. Give each candidate a place of its own, per the `separate-before-serializing-shared-state` principle: a worktree delegate when it edits the repo, otherwise a shared delegate with its own output directory outside the repo.

## Phase B: Fan out

Start every candidate in one turn. Each brief holds the task, the path to the shared grounding, its output path, and an ask for the artifact plus a short rationale that names the alternatives it considered and what it rejected. Tell each candidate to load the `principles` skill and read the principles you name for its job. Say that it is one Phase B candidate, so it produces its artifact and does not run the arena itself.

If a candidate produces no output, proceed with N-1 and note the dropout.

## Phase C: Cross-judge

After all candidates complete, start one fresh delegate as the judge, on another vendor's model. It sees the rubric and the candidates by neutral label, without which model made which. It scores each criterion and recommends a base with a rationale, and edits nothing. It runs in parallel with your reading in Phase D. Don't start it while candidates are still writing.

## Phase D: Pick a base

Read every candidate end to end before picking. Score each against the rubric criterion by criterion, not on holistic feel, and compare with the cross-judge. Agreement on the base confirms the pick. Disagreement means one of you is biased or the rubric was ambiguous. Read both rationales before deciding.

Pick the base a future maintainer can extend most easily without breaking invariants. When two feel tied, prefer the cleaner boundary or smaller API, per the `subtract-before-you-add` principle.

## Phase E: Graft

Walk each losing candidate once more for what is worth porting into the base, usually one or two things per candidate, not most of it. Fold each graft in by hand, per the `redesign-from-first-principles` principle, so the result stays coherent under one mental model. Don't paste mechanically.

If the candidates converge on one shape, that is strong agreement. Note it and ship the consensus shape. No graft is needed. If they wildly diverge, Phase A was under-specified. Reframe and re-run once rather than averaging the divergence. If the re-run diverges too, report the divergence instead of a pick.

## Phase F: Verify

Verify the synthesized artifact like any other output, per the `prove-it-works` principle. If verification finds a problem the arena missed, either Phase A was wrong (re-frame and re-run) or a candidate caught it and you missed the graft (go back to Phase E). Don't paper over it.

## Outputs

One synthesized artifact, with a short synthesis note alongside naming the base and why, each candidate's model, the judge's model and verdict, each graft with its source candidate, what was rejected and why, any convergence or dropouts, and the verification result.
