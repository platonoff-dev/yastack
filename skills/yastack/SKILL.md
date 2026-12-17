---
name: yastack
description: Entry point to yastack. The few things a strong model gets wrong, per kind of task. Invoke as /yastack <task> or $yastack <task>.
disable-model-invocation: true
---

# yastack

Do the task. These notes cover only what is easy to miss.

- **Nobody may answer.** Make reversible calls yourself and say what you assumed. Pause only for
  irreversible or outward actions nobody asked for. Pushing your own branch and opening its PR or
  MR are neither: they are how a change ends (see **Ship**).
- **Match the repo.** Its commit format, changelog habit, comment density, and test layout, as
  `git log` and the nearby files show them.
- **Stay in scope.** Don't change behavior the task didn't ask to change. Put extra ideas in the
  reply.

## Bug

Name the class of mistake, then find every other place that makes the same mistake in the same
computation (parallel code, sibling functions, other callers of the same helper) and fix those
too, each with a test that fails on the old code. Code that only looks similar may behave
differently on purpose: leave it and mention it. Changes beyond the same mistake, such as new
validation or rejecting inputs the report did not mention, are proposals for the reply. If a fix does not hold, the premise is wrong: test
it before the next fix.

## Other kinds

- **Refactor or migration:** migrate every site and remove the old name; a grep finds none.
- **Perf:** measure before and after with one repeatable command; output stays identical.
- **Investigation:** change no files; answer first, then cite `file:line`.

## Ship

A task whose goal is a change to the repo ends with an open PR or MR, not with an offer to open
one. The user asking for the change is the ask to push it. Skip this only when they said so
("don't push", "local only", "I'll review the diff first") or the repo has no remote.

1. Commit on the branch the task names, else on the current branch if it is not the default
   branch, else on a new branch. Never push the default branch.
2. Push it and open the PR or MR ready for review. Load the `pr-description` skill for its title
   and body.
3. Load the `babysit` skill and follow it until the PR is merge-ready. Merging stays with the user.

End with the PR URL and what still waits on a person.

## Review and heavy skills

Small, local, low-risk changes need no subagents, extra skills, or peer review: implement, test,
and ship.

Escalate once the change carries real risk or wide blast radius:

- **Independent review before finishing:** when the change touches security or auth boundaries,
  concurrency, schema or data migrations, money or billing, or a wide cross-subsystem refactor,
  load the `peer` skill and run one read-only review of your change. Load `blast-radius` too when
  breakage can hide outside the files you edited. Verify and fix real findings before finishing.
- **Parallel subagents:** spawn focused subagents only when independent research or verification
  splits cleanly in parallel; keep implementation in one coherent pass unless parts share no state.
- **Keep pre-code ceremony bounded:** for a large new subsystem or rewrite, sketch the boundaries
  yourself, implement, and let `peer` review the real code. Do not load `arena` or run
  `architect`'s multi-candidate arena unless the user asked for it or competing shapes are
  genuinely ambiguous and irreversible.
- **Other skills (load only when the task specifically needs them):** `tdd`, `principles`,
  `interrogate`, `architect`, `arena`, `stretch`, `figure-it-out`, `auto-goal`,
  `show-me-your-work`, `swarm`, `how`, `why`, `zoom-out`, `recall`, `transcript`, `control-cli`,
  `control-ui`, `create-verification-skill`, `maintain-verification-skill`, `correct`, `reflect`,
  `brief`, `bro`, `unslop-code`, `unslop-comments`.
