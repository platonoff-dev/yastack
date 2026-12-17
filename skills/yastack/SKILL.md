---
name: yastack
description: Entry point to yastack. The few things a strong model gets wrong, per kind of task. Invoke as /yastack <task> or $yastack <task>.
disable-model-invocation: true
---

# yastack

Do the task. These notes cover only what is easy to miss.

- **Nobody may answer.** Make reversible calls yourself and say what you assumed. Pause only for
  irreversible or outward actions nobody asked for.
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
- **Push for review:** push only the branch the task names; never the default branch. Load the
  `pr-description` skill when opening or updating a PR or MR.

Subagents, reviews, and the other yastack skills cost time and tokens. Use one only when the task
is large or risky enough to need it: `architect`, `arena`, `interrogate`, `peer`, `blast-radius`,
`stretch`, `tdd`, `principles`, `figure-it-out`, `auto-goal`, `show-me-your-work`, `swarm`, `how`,
`why`, `zoom-out`, `recall`, `transcript`, `control-cli`, `control-ui`, `create-verification-skill`,
`maintain-verification-skill`, `correct`, `reflect`, `brief`, `bro`, `unslop-code`,
`unslop-comments`.
