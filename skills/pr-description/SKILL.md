---
name: pr-description
description: "Write or update a PR or MR title and description a reviewer can judge in a minute: problem and fix, choices the ask left open, blast radius, what was and was not verified, and where to look. Use when opening or updating a PR or MR, for 'write the PR description', or before handing a branch to review."
---

# PR description

A PR description has one reader: a reviewer with many PRs in the queue and no memory of this work. In under a minute they decide to merge, ask for changes, or read the diff closely. The description exists to make that decision fast and right. It is also the record of why the change was made, and on a repo that squash-merges it becomes the commit message. This page says PR for both GitHub pull requests and GitLab merge requests.

The diff already shows what changed. The description says what the diff can't: the problem, the choices nobody asked for, what else it can break, what was actually run, and what the reviewer needs to decide.

A description fails when it narrates the diff file by file, fills template headings with "None" or "N/A", hides a change the ask didn't request, or claims "tests pass" without saying what ran at the current HEAD.

## 1. Ground in the branch

Read before you write. A summary from memory or from someone's notes is a claim about the branch, not the branch.

- The base branch the PR targets (the default branch unless told), and `git log <base>..HEAD`.
- `git diff <base>...HEAD`, in full.
- The issue, brief, or ask the branch answers, and any notes or decision log from the run that made it.
- The repo's PR template (`.github/pull_request_template.md`, `.github/PULL_REQUEST_TEMPLATE/`, `.gitlab/merge_request_templates/`) and the title style its history shows.

Then compare the diff against the ask, hunk by hunk, and list every change the ask did not request or settle: an extra fix, a new default, an edge-case choice, changed output, a removed public name, a new dependency. Each one goes in the description. Do this even when you wrote the branch yourself.

## 2. Verify what the description will claim

Claim only checks that ran against the current HEAD, each with its command and result. A result from before the last commit or from someone's notes is not proof for this HEAD: rerun it, or say where it came from.

- Run the repo's test command and the issue's repro at HEAD.
- Run each new regression test against the base and say that it fails there. A new test for a refactor or speedup should pass on both: say that it pins behavior the change keeps.
- For each unasked behavior change, run one command that shows its effect before and after.
- Name the behavior no test pins and what you could not check (no staging, Windows untested, benchmark not rerun, no real data). A stated gap is worth more than a confident blank.

This is the evidence a reviewer needs, not a review. Skip random sweeps, simulations, and repeated timing runs unless the PR's claim is itself a number, and then run it once at HEAD. If you can't tell what else the change touches from the diff and its callers, load the `blast-radius` skill instead of writing "low risk".

If a check fails, or the branch carries a change you think should not merge, say so in the first lines and do not write a description that reads as ready.

## 3. Write

Scale the description to the change.

**Small, obvious change** (one behavior, one test): a title and 60 to 150 words of prose, with no headings. Say what was wrong, what happens now, any choice the ask left open, and how you checked, including that the new test fails without the fix.

**Anything bigger or riskier:** one screen, in this order. Drop any section with nothing real under it.

- **Summary.** Two to four sentences: the problem, the fix, the effect a user sees, and the issue link. An unasked change that alters what users see or pay goes here, in bold, not further down.
- **Review focus.** One to three questions for the reviewer, most important first: "Should invoices change too, or go in their own PR?" Where no decision is needed, name the one place in the diff that deserves the closest read.
- **Decisions.** Each choice the ask left open and each assumption you made, with the alternative you rejected and why. One bullet each.
- **Risk.** What else changes because of the diff: other commands or callers, stored data, output that scripts parse, money, a removed public name. Say how you know each one, and how to roll back when that isn't obvious. One sentence when the change is local.
- **Verification.** Commands run at HEAD and what they showed, with the one before and after that proves the fix. Then the gaps, under "Not verified".

Rules for the text:

- **Title.** Imperative and specific: "Round report hours after summing exact minutes", not "Fix bug" or "Update report.py". When the branch carries an unasked behavior change, the title names it too, because many reviewers read only titles. Follow the repo's title convention as its history shows it.
- **Budget.** The text outside `<details>` reads in under a minute: about 250 words for a medium change, 300 at most. To fit, cut how you explored (sample sizes, sweep statistics, command transcripts) and restated diff. Keep every consequence, decision, and gap.
- **Fold bulk.** Long command output, extra before and after cases, and per-file notes go at the end in a `<details><summary>` block. The before and after that proves the fix stays in the main text.
- **Don't narrate the diff.** No file-by-file tour. Name a file or function only where the reviewer should look or where the point depends on it.
- **No filler.** Never write a heading, field, or bullet whose content is "None", "N/A", or a restatement. Leave it out.
- **No attribution footer.** Leave out "Generated with" and model credit lines unless the repo or the user asks for them.
- **Numbers over adjectives.** "39 s to 0.4 s on a 40,000-line log", not "much faster".

**With a repo template,** fill its headings in its order instead of the shape above. Put the review focus and decisions under the template heading that fits, or add one short heading for them right after the first section when none fits. Don't stack a second structure on top. A checklist box is a claim: tick only what is true at HEAD, and leave the rest unticked with a few words of reason. When a required section has nothing, one honest clause ("No schema change.") beats "N/A".

**When the branch changes after review,** rewrite the description to match the new HEAD. Say what changed since the last review in a comment, not in a growing changelog inside the description.

## 4. Trim and check

Load the `unslop-prose` skill and make one pass over the draft. Then check:

1. Every claim about behavior, output, files, and verification matches what you read or ran at HEAD. A claim about what you ran names only what you ran.
2. Every unasked change from step 1 appears, and the one that matters most is in the summary or title.
3. A reviewer who reads only the title and the first paragraph knows whether to worry.
4. The text outside `<details>` fits the budget.

## Reply

Put the title and description where the task asks: on the PR through the forge's CLI or API, in a file, or in a fenced block in your reply. Creating, pushing, or merging the PR is outside this skill, so do it only when the task asks. Below the description, tell the user anything they should know before merge, such as a failing check or a change the ask didn't cover.
