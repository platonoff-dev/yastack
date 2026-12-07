---
name: principles
description: "Index of short engineering rules (principles), each with the condition it applies under. Load it when the user names a principle, or when non-trivial work involves debugging, a second failed fix, refactoring, designing types, state, or APIs, retry-safe operations, a migration, writing tests, measuring perf or eval results, checking work before calling it done, or delegating to subagents. Skip it for one-line edits and plain questions."
---

# Principles

A principle is a short rule with a condition. Each one lives in its own file next to this one. This file is the index.

Other skills and playbooks name a principle as the `<name>` principle. Its file is `<name>.md` in this skill's base directory, linked below. Read it from there. Never resolve a principle path relative to another skill or to the working directory.

- Each line below is the principle: a condition and its rule. Apply the rule whenever its condition holds. Open the file for the full pattern when the decision is non-trivial or a step names the principle.
- The user names a principle, or a skill or playbook step you are on names the `<name>` principle → read its file, even if its condition looks unmet.
- A condition can start to hold mid-task, such as a second failed fix or a number you are about to measure. Read the principle then.
- In your reply, name each principle that shaped a decision and the choice it changed. Cite only principles whose file you read this session.
- A principle is a file, not a skill. A brief that needs a principle names it as the `<name>` principle and tells the subagent to load the `principles` skill and read it.

## Core

- [Redesign from First Principles](redesign-from-first-principles.md). Integrating a new requirement into an existing design. Redesign as if it had been foundational from day one.
- [Attack the Premise](attack-the-premise.md). Two or more fixes that share one premise have failed the same gate. Write the premise down and test it directly before you write another fix that assumes it.
- [Subtract Before You Add](subtract-before-you-add.md). Changing a system, sizing a diff, or tempted to add an abstraction, layer, option, or guard. Bias to deletion: remove first, then make the smallest change by custom code left behind, not by edited call sites.
- [Minimize Reader Load](minimize-reader-load.md). Reviewing or shaping code that's hard to trace. Count layers and hidden state, collapse one-caller wrappers, shrink mutable scope.
- [Outcome-Oriented Execution](outcome-oriented-execution.md). Planned rewrites, migrations, or a new internal API replacing an old one. Migrate every caller and delete the old path in one wave, no compatibility shims; breakage only inside declared phases.
- [Experience First](experience-first.md). Product, UX, or feature-scope tradeoffs. Choose user delight over implementation convenience.
- [Exhaust the Design Space](exhaust-the-design-space.md). A novel interaction or architectural decision with no precedent. Build 2-3 competing prototypes and compare before committing.
- [Build the Lever](build-the-lever.md). Any non-trivial work. Build the tool that does or proves it (codemod, script, generator), not by hand. The tool is the artifact a reviewer reruns.

## Architecture

- [Model the Domain](model-the-domain.md). Writing stateful logic, or code that branches a lot or repeats a shape assumption across files. Encode the domain in a structure (state machine, typed model, table or registry, reducer, boundary, the right collection) instead of scattered conditionals.
- [Boundary Discipline](boundary-discipline.md). Wiring validation, error handling, or framework adapters. Guards at system boundaries, trust internal types, keep business logic pure.
- [Type System Discipline](type-system-discipline.md). Designing types or a signature in any typed language. Make illegal states unrepresentable, brand primitives, parse external data at boundaries.
- [Make Operations Idempotent](make-operations-idempotent.md). Designing commands, lifecycle steps, or loops that run amid crashes and retries. Converge to the same end state.
- [Separate Before Serializing Shared State](separate-before-serializing-shared-state.md). Concurrent actors might write the same file, branch, key, or object. Eliminate the sharing first.

## Verification

- [Prove It Works](prove-it-works.md). After a task, before declaring done. Verify against the real artifact, not a proxy or "it compiles".
- [Fix Root Causes](fix-root-causes.md). Debugging. Trace each symptom back to the first place the system went wrong and fix it there. A guard is a fix only when the state it handles is legitimate.
- [Sequence Work into Verifiable Units](sequence-verifiable-units.md). Multi-step work (sweeps, migrations, runs of similar edits) and how you stack commits and PRs. Break work into small units that each end in a check, verify each before the next, and order delivery so the sequence proves itself.
- [Test Behavior, Not Implementation](test-behavior-not-implementation.md). Writing, changing, or keeping a test. Assert what the code's users can observe, so the test fails when that behavior breaks and keeps passing when only the internals change.
- [Explain the Number](explain-the-number.md). Apply before you measure, and before you trust, report, or act on a number you measured (a speedup, a regression, a throughput, a latency, or an eval result). Find what limits it, and rule out that it measured something other than the work you think.

## Delegation

- [Guard the Context Window](guard-the-context-window.md). Context fills up: large outputs, long files, repeated reads, fan-out planning. Route bulk to subagents, keep summaries in the main thread.

## Meta

- [Encode Lessons in Structure](encode-lessons-in-structure.md). You catch yourself writing the same instruction a second time. Encode it as a lint, metadata flag, runtime check, or script instead of more text.
