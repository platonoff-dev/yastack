# Perf issue

**You own the measurement story. Plan, review, verify the numbers.** Tie every fix to a measurement, don't read source instead of measuring.

1. Capture a baseline trace and state the target number (the user's, or one you set from the symptom and say so). Vet the baseline, and each later number, with the `benchmark-checklist` skill. Then load the `stretch` skill with `Skill` and estimate the ceiling before you plan. The target is the floor, not the finish.
2. Trace the code to ground hypotheses. Don't claim a perf ceiling without running it first.
   Try the performance mantras in order, cheapest first:
   1. Don't do it. Stop work whose result nothing uses rather than cheapening it.
   2. Do it, but don't do it again.
   3. Do it less.
   4. Do it later.
   5. Do it when they're not looking.
   6. Do it concurrently.
   7. Do it cheaper.

   Prefer the earliest mantra that reaches toward the ceiling. Meeting the target with a later one is not a reason to skip an earlier one.
3. Plan the fix from the trace. Delegate implementation to a subagent with the trace finding, the files in scope, and the target number, and have it return the diff. Review the diff. Capture a post-fix trace.
   Apply the `sequence-verifiable-units` principle, verifying each attempt before trying the next.
4. Parse and compare the artifacts (JSON to sqlite, diff). "Inconclusive" or wrong-surface is not a pass. Flag it.
5. Cite the measurement in the PR.
6. Read the [Opening a PR](opening-a-pr.md) playbook with `Read` and run it.

**Reply:** baseline number, post-fix number, delta, artifact path, and the `stretch` skill's report lines.

For sustained improvement against a metric rather than a one-off fix, read the [Hillclimb](hillclimb.md) playbook with `Read` and follow it instead.
