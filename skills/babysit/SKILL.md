---
name: babysit
description: "Stay with an open PR or MR and fix what blocks it until it is merge-ready: failing checks, conflicts with the base, and review comments. Never merges. Use right after opening a PR or MR, for 'babysit', 'get this PR green', 'fix it until it is merge-ready', or a PR to land."
---

# Babysit

Opening a PR is not the end of the work. CI runs checks the local suite does not, the base moves,
and reviewers ask for changes. Babysitting means you handle those yourself, so the user does not
have to come back and say "fix the problems until it is merge-ready".

**Merge-ready** means all of these hold at the PR's current head:

- Every check passed. A check that is skipped or neutral is fine.
- The branch merges into its base without conflicts.
- Every review thread and comment from someone else is fixed, or answered with a reason.
- No review still requests changes you have not addressed, and the PR is not a draft.

What is left after that belongs to people: an approval, and the merge. Never merge, approve your
own PR, or turn on auto-merge unless the user asks.

## Read the state

`scripts/pr_state.py` prints the whole state in one go for GitHub (`gh`) and GitLab (`glab`):
the checks with their log links, conflicts, the review decision, and the unresolved review threads
with their text. Run it by its absolute path under this skill's directory, from the repo.

```bash
python3 <base>/scripts/pr_state.py [PR]          # state now; exit 0 merge-ready, 1 blocked, 2 checks pending
python3 <base>/scripts/pr_state.py --wait [PR]   # block until no check is pending, then print the state
```

It matters because the usual commands hide part of the state. `gh pr view --comments` does not
show inline review comments, and `gh pr checks` exits nonzero while checks are still pending.

## Wait without polling by hand

Checks take minutes. If your session has a tool that watches a PR and wakes you on new check
results or reviews, use it. Otherwise run `pr_state.py --wait`: in the background if your harness
tells you when a background command exits, else in the foreground with a timeout of 10 minutes or
more. Do not write `sleep` loops. Do not end your turn to wait unless something will wake you.

## Fix the blockers

Work in this order, because each step can change the next: conflicts, then failing checks, then
review comments.

- **Failing check.** Read its log before you touch code (`gh run view <run-id> --log-failed`, or
  `glab ci trace <job-id>`). Find the command the CI config runs for it, run that command locally,
  and fix the cause. Never skip, delete, or weaken a check or a test to make it pass. If the
  failure cannot come from the diff (the base fails the same way, or a runner or network error),
  rerun it once. If it fails again, report it and stop.
- **Conflict.** Merge the base into the branch, or rebase onto it, whichever the repo's history
  does. Rerun the tests. Force-push only your own branch, and only with `--force-with-lease`.
- **Review comment.** Do what it asks when it is in the task's scope, then reply on the same
  thread with what changed and the commit. When it is out of scope or wrong, reply with your
  reason instead of changing code. Answer every comment, including the ones you decline.

Commit each fix with a message in the repo's format and push. When a fix changes what the PR
description says, update the description with the `pr-description` skill. Then wait and read the
state again.

## Stop

- **Merge-ready:** stop and report.
- **The same check fails the same way three rounds in a row,** or only a person can unblock it (a
  permission, a secret, a decision): stop and report what you tried.

Report the PR URL, the head commit, what you fixed and how, which comments you declined and why,
and what waits on a person.
