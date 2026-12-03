# Feature

**You own the design. Plan, review, verify.** Delegate implementation. Stay in the lead.

1. Trace the affected subsystem.
2. Load the `stretch` skill with `Skill` and list what an expert's version handles beyond the ask. Give the items that serve the goal to the design. The rest become proposals.
3. The `architect` skill for parallel design exploration.
4. Write the throughput checkpoint as four items in your checklist. A dimension that genuinely does not apply (single file, no fan-out) keeps its item with `n/a: <reason>` rather than being dropped:
   - **Blocking first steps.** Gates run before fan-out.
   - **Independent workstreams.** Disjoint files, services, or layers parallelize. Shared writes serialize.
   - **Shared mutable state.** Default to splitting the target (the `separate-before-serializing-shared-state` principle). Serialize only for real invariants.
   - **Smallest safe decomposition.** If one worker is best, name why.
5. Delegate code-writing to a subagent using `Agent` with a specific scope (file paths, named data shape and its organizing structure per the `model-the-domain` principle, a state machine over scattered booleans, a table/registry over branching, a typed model over repeated shape assumptions, chosen before the delegate writes logic, and success criteria).
   - Pass the absolute path of this playbook and tell the subagent to read it first, per the [Subagents](../SKILL.md#subagents) section.
   - When the implementation admits multiple valid shapes (error handling, abstraction layer, test structure), delegate via the `arena` skill instead so the runners surface the alternatives and the cross-judge guards the pick.
   - Delegation is mandatory: no skip-with-reason escape, and the `laziness-protocol` principle does not override it (the gain is review separation, not lines saved). A subagent forbidden to spawn satisfies this by owning the diff directly with the same review separation. No "standing by" reply that waits on a nested agent.
   - Comments per [Comments](../SKILL.md#comments). Surgical edits, re-ground against the source for upstream-derived files. Port shared-primitive improvements to all consumers and verify each. Commit liberally.
6. Verify on the matching surface. "Inconclusive" or wrong-surface is not a pass. Flag it.
7. Rebase into small, ordered commits. Stack follow-ups.
   Use the `sequence-verifiable-units` principle, building, verifying, and committing each small unit before the next.
8. If the design is contested, run the `interrogate` skill before shipping.
9. Read the [Opening a PR](opening-a-pr.md) playbook with `Read` and run it.

Code-coupled work (one feature, one migration) goes to a single owner with the checkpoint inline. That owner fans out internally after the blocking phase. Parent-level fan-out is for slices that produce independent artifacts (audits, cross-subsystem investigations, competing experiments). Rewrite the checkpoint at phase boundaries. Spawn a fresh owner rather than chaining interrupts.

**Reply:** what you built, what you chose and why, the throughput checkpoint, open decisions, and the `stretch` skill's report lines. Tables for design alternatives.
