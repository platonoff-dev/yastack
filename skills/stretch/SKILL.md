---
name: stretch
description: Treat a stated target as the floor, not the finish. Before you design, estimate how far the result could go (work that need not run at all, a speed-of-light bound, the whole bug class, the asked feature done the way an expert would), then climb toward it in verified commits. Use when a perf goal, bug fix, or feature names what to reach, or when the user asks to push further or see how far it can go.
---

# Stretch

The number in the task is a guess about what is possible. "Make it 2x faster" usually means "I don't know it could be 50x". Users and models both anchor on human-sized estimates, so the stated target is where your search starts, not where it ends.

Stretch the outcome, not the diff. Every kept change still needs its own evidence, and the smallest change that reaches each new level wins. Stretch goes deep on what was asked, never wide: new surface and changed behavior the user did not ask for are proposals, not commits.

Step 1 names the `explain-the-number` and `attack-the-premise` principles. Load the `principles` skill to read one only when you want its full pattern.

## 1. Find the ceiling before you design

Estimate the best result the problem allows, before you pick a design. A design chosen to meet the ask caps what you can reach. Write down how you got the estimate, because the report needs it.

Start with level 1 for every task, then take the level that matches the task:

1. **Work that need not run.** Ask whether the work has to happen at all, happen every time, or cover all the input. A job that reprocesses yesterday's data, a check that the caller already did, or a page nobody opens is the biggest lever there is. Name the premise the task takes for granted and test it, per the `attack-the-premise` principle.
2. **Performance.** Compute the speed-of-light bound: the time the work that can't be skipped takes on this machine. Count the bytes to read and write, the round trips, and the computation no algorithm can avoid. Time each against the machine (`cat file > /dev/null` for a read, a minimal loop for compute). Name what separates the current result from that bound, per the `explain-the-number` principle.
3. **Bug fix.** The ceiling is the class, not the instance. Find every other place the same mistake happens: `grep` the pattern, read the sibling functions, and check the other callers of the same API. Then ask what would make the mistake impossible to write again: one shared helper, a type, a lint, or a test that fails on the old code.
4. **Feature.** The ceiling is the asked behavior done the way an expert would do it: its edge cases, failure modes, and tests. It is not a bigger feature. Sort each item an expert would add:
   - **Depth** makes the asked behavior correct or robust, and a user of the ask would call its absence a bug. Build it.
   - **Breadth** adds surface the ask did not name (a flag, option, command, config key, output format, abstraction for a future caller) or changes existing behavior. Never build it. List it as a proposal, unmeasured, in one line each.

The bound comes from the problem and the machine, not from the current code. The language, the libraries, and the architecture in use today are assumed constraints unless the task or the repo names them as rules. Compute the ceiling without them, then note what each one costs. Behavior the task or the repo's instructions say to keep stable is a real constraint.

For a numeric target, ask what would have to be true to reach 10x the ask, and 100x. Sort each obstacle as a real constraint, an assumed constraint, or a missing check.

## 2. Plan from the ceiling, commit in layers

Choose the design that reaches toward the ceiling. Order its commits so the first one meets the ask on its own. That commit is the floor the user can always take, so the user can keep or drop each later commit separately.

Make the first commit a layer of the ceiling design, not a cautious fix that a later commit throws away. A cautious first design anchors every step after it.

## 3. Climb in verified steps

Take the biggest lever first: skip the work, then change the algorithm or data structure, then change the architecture, then tune. One 10x idea beats ten 10% tweaks.

Make one change, measure it, then keep it or revert it. After every step, run the check that verified the ask, plus the tests that guard behavior. Revert a step that doesn't move the result past noise or that breaks behavior. A plateau means switch to another kind of idea, not stop.

## 4. Stop on a reason

Stop when one of these holds:

- The result is close to the ceiling from step 1: within 2x of a numeric bound, or every instance of the bug class fixed with a guard in place.
- The remaining gap sits behind a real constraint you can name.
- The next step needs a call only the user can make: a new dependency, a language or architecture change, a public API change, a product behavior change, data deletion, or work outside the stated goal. Prototype it on a branch and measure it, then report it as a proposal with the number. Don't merge it. A measured proposal lets the user decide in one read, while a guess about what a change "might" gain does not.
- The stretch has cost as much again as the ask did, and the last two kept steps each gained less than 20%.
- For a feature or bug fix, the lines beyond the ask outgrow the lines that meet it. Cut back to the depth items that matter most and move the rest to proposals.

Meeting the user's number is never a reason on its own. A ceiling that only holds inside an assumed constraint is not close to the ceiling.

## Report

Add these lines to the reply of the task you are on:

- The target that was asked, and the commit that meets it on its own.
- The final result.
- The ceiling estimate and how you computed it.
- What still separates the result from the ceiling, marked as a real constraint, an assumed constraint, or a missing check.
- Each proposal you held for the user. A perf or architecture proposal comes with its branch and measured result. A feature breadth item is one unmeasured line.
