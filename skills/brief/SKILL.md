---
name: brief
description: "Turn a rough ask into a short, sharp brief: what to reach, what is off limits, and the gaps the ask missed. Use for /brief, 'write a brief', or before filing an issue for an agent."
---

# Brief

A brief has two readers. First, the user, who must be able to scan it in under a minute and verify it matches what they want. Second, a smart implementing agent that already has the repo and its `AGENTS.md`.

The job of a brief is to sharpen the user's ask, settle product decisions before work starts, strip out guessed "how" constraints, and surface gaps or traps the user did not see. It is not a spec, a codebase tour, or a test plan. Write no design or task docs, start none of the work, and commit nothing.

A brief fails in three ways:

- **Too thin.** Leaves product decisions or real traps unstated, so the agent guesses wrong.
- **Too tight.** Turns the user's guessed "how" into orders instead of leaving the method open.
- **Too long.** Dumps codebase maps, file-and-line lists, repeated decisions, or test matrices that bury the point and slow the user down.

A change with one obvious shape and one obvious check needs no brief. Say so, hand the ask back with its check added, and stop.

## 1. Ground quietly

Read what the ask touches: the code, the docs, the issue, this conversation. Run a cheap repro when relevant. Never ask the user a fact you can check yourself.

Read the code to spot gaps, traps, and real constraints, not to summarize the codebase for the next agent. Keep your research notes out of the brief unless a smart agent reading the repo would miss them.

Open your first reply to the user with a two-sentence restatement of the goal and the problem behind it.

## 2. Find gaps and sort limits

Before asking anything, check what the ask missed or over-constrained:

- **Premise.** Does this work assume something false, or treat a symptom when a different change is needed? For a pile of problems in one area, load the `zoom-out` skill first.
- **Gaps and traps.** Look for what a user of the ask would call a bug or surprise if missed: another copy of the same bug (sibling functions, other callers), a hidden coupling, a security or rollback trap, an edge case, or tempting extra scope to keep out.
- **Numbers.** If the ask names a target such as "2x faster", check whether a much better bound is realistic.
- **Guessed "how" vs real limits.** Every named function, file layout, library, or step order in the ask is either a real constraint (keep it, with its reason) or a guess (drop it, or ask if unsure).

## 3. Interview

Ask the user only for decisions they own:

- Trade-offs when goals conflict.
- Scope edges: which gaps or edge cases are in, and what is explicitly out.
- What must not change, and why.
- Anything irreversible, outward-facing, or outside the repo's standing rules.
- Any "how" from the ask where you cannot tell if it is a constraint or a guess.

Ask in one numbered round right after the restatement, most important first, at most seven questions (fewer is better). Give each question a recommended answer and a one-clause reason, worded so "yes" accepts it. Use a second round only for questions an answer opened. Skip the round and say so when no decision is open.

Never ask about facts you can check, choices an experiment can settle, reversible implementation details, or git or PR rules. Take commit, push, and PR rules from the repo's instructions, and never invent permissions or bans that neither the user nor the repo gave.

When nobody can answer, take your recommended answers and mark them as assumed.

## 4. Write

Write short, scannable prose under at most four headings. Drop any heading that has nothing under it. State every requirement, decision, or limit once.

- **Goal.** One short paragraph: what changes, for whom, and why. Include any high-level delivery shape the user decided (such as splitting into stages).
- **Done when.** Short bullets for the observable outcomes, invariants, and checks that define done. For a bug or CLI task, include a compact runnable repro or command and expected output, plus a regression test if not obvious. For a larger task, state the behavioral bar and non-obvious checks (staging verification, rollback drill, docs).
- **Limits.** Hard boundaries, what must not change, and what is out of scope, each with a brief reason.
- **Watch out.** Optional; omit when empty. Only what a smart agent reading the repo would miss or cannot find there: a non-obvious trap or hidden coupling in one or two sentences (no call-site catalog), what was already tried and ruled out, an external or deploy constraint, a stale doc, a fork to settle by experiment, or a repo-specific skill to load.

Rules for the text:

- **Target human scan speed.** A small task fits in 100 to 250 words. A large multi-part task fits on one screen (roughly 300 to 500 words).
- **No codebase tours or file-line dumps.** Never include commit SHAs, line numbers, internal symbol inventories, or lists of where current code lives. Name a file, command, or skill only when the user requires touching or avoiding it, or inside a runnable check.
- **Trust a smart implementer.** Do not write an exhaustive unit-test matrix (state behaviors and invariants instead). Do not repeat CI, lint, test, or git rules already in the repo's `AGENTS.md`. Do not add `Decided`, `Open to you`, or `Report` sections: decisions already live in Goal and Limits, normal engineering choices are already open, and a smart agent already reports evidence.
- **Outcomes, not steps.** State what to reach, not how to build it. Number steps only when order itself is a requirement.
- **Plain prose.** No caps-lock shouting, no stacked "must", no filler.

## 5. Trim and check

Before replying, make one strict editing pass over the draft:

1. Cut every sentence a smart agent can learn by reading the repo itself.
2. Cut every file path, line number, and symbol name that is not part of the external contract or a runnable check.
3. Merge any point that appears in more than one section.
4. Verify every factual claim (especially about current behavior, edge cases, or matching outputs) against what you actually read or ran in step 1.
5. Check that no guessed "how" crept back in as an order and no git or PR rule was invented.

Do not spawn a cold-read subagent by default. Use one only when the task is unusually risky and you want a second check for ambiguity or false claims, and never let it pad the brief with answers to minor questions.

## Reply

Put the brief in one fenced block, ready to paste into an agent or issue. Below the block, add a short note only if you made unconfirmed assumptions or skipped the interview. File an issue or start work only on the user's go-ahead.
