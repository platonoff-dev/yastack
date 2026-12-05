# Bug fix

**You own this task. Plan, review, verify.** Delegate investigation and the fix to subagents, stay in the lead.

Be scientific. Every shipped line traces to runtime evidence. Belt-and-suspenders that "might help" is a hypothesis, not a fix. It does not ship. When evidence refutes a hypothesis, revert what it motivated. The smallest change the evidence justifies ships, nothing more.

1. Reproduce it yourself on the matching surface via the matching control skill, `control-cli` for CLIs and TUIs or `control-ui` for browser, Electron, and web UIs, even when a debug or instrumentation protocol says to ask the user to reproduce. Ask the user only with a stated, specific reason the control surface cannot reach the target, and only after driving it as far as it goes. If it won't reproduce directly, synthesize the trigger, tighten conditions, or instrument until it fires.
2. Binary-search the cause, per the `fix-root-causes` principle. Form the candidate hypotheses, then rule them out until one survives. After a second failed fix, switch to the `attack-the-premise` principle.
   - Seed them with a trace of the affected subsystem and the `why` skill for regression history.
   - Each pass, take the split that cuts the most remaining problem space, get runtime evidence, eliminate.
   - When program state is unclear, add instrumentation or logging and read it as the code runs. Don't guess.
   - Drive a long or stubborn hunt with the `auto-goal` skill, with the condition that runtime evidence confirms one surviving mechanism and rules out the other candidate hypotheses.
   - Confirm the surviving *mechanism* with runtime evidence before the step-3 `architect` fan-out.
3. Plan the fix. First load the `stretch` skill and find the bug class: every other place the same mistake happens, and what would stop it being written again. The reported instance's fix lands first, in its own commit. Each other instance needs its own failing repro, like the first. If the fix crosses a function boundary, run the `architect` skill first. Delegate implementation to a subagent with a specific scope. Pass the absolute path of this playbook and tell the subagent to open and read it first. Tell it to return its worktree, branch, commits, and the repro output from before and after the fix.
4. Verify on the same surface. The original repro now passes. "Inconclusive" or wrong-surface is not a pass. Flag it. Unit tests show branch behavior, not bug absence.
5. Stage the commits so the failing repro lands before the fix in git history. See the `tdd` skill for the failing-test-first cadence when the bug has a cheap local test path. Skip the `tdd` skill when the test would be expensive, integration-heavy, or unclear.
   This is the canonical `sequence-verifiable-units` principle, the failing test first and the fix on top.
6. Open and read the [Opening a PR](opening-a-pr.md) playbook and run it.

**Reply:** what was broken, root cause, fix, how you verified, and the `stretch` skill's report lines. Paste failing-then-passing repro output verbatim.
