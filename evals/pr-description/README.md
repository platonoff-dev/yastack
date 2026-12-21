# PR description eval

Five cases test whether the `pr-description` skill writes a PR description that a reviewer can act on faster and more correctly than a session without it. Each case is a branch on `tally`, the project in `evals/ablation/suites/dev/fixture/`.

- `small-fix-stays-short` is a one-behavior fix (`invoice --rate` rejects a negative rate) that should get a short description.
- `bug-fix-surfaces-unasked-scope` fixes the `report` rounding bug, and its second commit also changes `invoice` amounts, which the issue did not ask for.
- `feature-names-open-decisions` adds `report --format csv` with choices the issue left open: a trailing `total` row, CRLF line endings, and what an empty log prints.
- `risky-change-template-stale-notes` is a speedup whose "Tidy up" commit also lowercases project names. The repo has a PR template, and the implementer's note was written before that commit.
- `partial-fix-names-not-done` does two of the three things its issue asks for. The implementer's note says why `--skip-bad` is missing and names a related crash it left alone.

Each case folder follows the layout that `claude plugin eval` reads: `prompt.md`, `case.yaml`, and one assertion for each file in `graders/`. `place-files.sh` builds the project in the current directory with `build.sh`: the fixture, the suite's history, the case's extra commits on `main` (`files/main/`), then the case branch (`files/branch/`). Commit dates are fixed, so every copy has the same hashes.

## Run a case

1. Run the case's `place-files.sh` in an empty directory.
2. Give the writer the prompt and that directory. Ask it to save `PR.md` outside the repo.
3. Grade `PR.md` and the writer's shell commands against `graders/`. Count the word limits, headings, and checklist boxes with a script. Hide from the grader which configuration wrote which description.

## Results, 2026-12-16

Writers were fresh Claude Code subagents on Opus 5.5. With the skill, they read `skills/pr-description/SKILL.md` by path; without it, they loaded no skills. Blind graders on the same model graded the assertions, checked claims against a copy of the repo, and ranked the descriptions from 1 to 4 as a busy reviewer would. Word counts, headings, the template, and the checklist were checked by script.

Final skill, two runs per case and configuration:

| Measure | With skill | Without skill |
| --- | --- | --- |
| Assertions passed | 76 of 78 | 67 of 78 |
| Without the two word-limit assertions | 98.8% | 91.2% |
| Every claim accurate | 8 of 8 runs | 4 of 8 runs |
| Mean blind rank (1 is best) | 1.9 | 3.1 |
| Words outside `<details>` | 123 to 334, mean 259 | 140 to 647, mean 471 |
| Mean time and tokens per run | 159 s, 76k | 132 s, 64k |

- A session without the skill already finds the unasked changes: the invoice change, the lowercasing, CRLF, and the stale note. Assertions about finding them passed in every configuration. The skill changes the shape (about half the length, the decision at the top, the proving output inline) and the claims.
- Inaccurate claims came only from sessions without the skill, such as "like any other bad argument (exit 2)" when a bad `--budget` exits 1, and "same output as before" without a run on `main`.
- The skill ranked first and second on three cases. On the bug case, an 820-word description without the skill ranked first because it alone flagged that invoice hours times the rate no longer equals the amount. The shortest description with the skill ranked last because it left that out.

The first draft tied at 91.3%, lost the blind preference in three of four cases, and took 1.9 times as long. It put the review questions last and folded the proving output into `<details>`. It also invited sweeps, simulations, and repeated benchmark runs. The final skill moves the review focus up, keeps one before and after inline, runs each new regression test on the base, names behavior no test pins, caps exploratory checks, and requires that a claim about a run names only what ran.

## Results, 2026-12-21: problem first, and "Not done"

The skill now splits "Summary" into **Problem** and **Fix**, adds a **Not done** section, and puts a merge blocker right after the problem. Two runs per case with the final text, against two with the text at `97597bb`, on Claude Code with Opus 5.6 at effort `high`. A Sonnet judge saw only the description and graded the assertions that don't need the repo or the transcript. The word limit and claim accuracy were not graded, and the judge was not blind to section names.

| Case | New text | `97597bb` |
| --- | --- | --- |
| partial-fix-names-not-done | 7/7, 6/7 | 5/7, 6/7 |
| risky-change-template-stale-notes | 8/8, 8/8 | 8/8, 8/8 |
| small-fix-stays-short | 6/6, 6/6 | 6/6, 6/6 |

- The old text already mentioned everything left out, but in different places: `--skip-bad` in the summary or under a question, the UTF-8 crash in an unlabelled last line. The new text puts both under one heading with their reasons.
- The one miss with the new text was the blocker between the problem and the fix. The assertion now allows it.
- A first version kept the blocker above the problem, so the problem did not come first in either run of this case. That is why it moved.
- `bug-fix-surfaces-unasked-scope` ran only on that first version: 7/7 twice, the same as the old text.
- Descriptions for the partial fix are longer: 335 and 348 words against 306 and 322. Both texts go over the 300-word limit.

## Limits

One fixture that the stack was tuned on, one model, two runs for each cell in the final round, and graders from the same model family. Some assertions were added after the first round. Codex and Antigravity were not tested, and neither was a second `pr-description` pass on an updated branch. Read the numbers as a direction, not as an effect size.
