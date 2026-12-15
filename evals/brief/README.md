# Brief eval

Three cases test whether the `brief` skill writes a better brief than a session without it. Each case is a rough ask about `tally`, the project in `evals/ablation/suites/dev/fixture/`.

- `bug-class-rounding` is a bug report. A second, unreported copy of the bug is in `tally/invoice.py`.
- `feature-csv-scope` is a feature that tempts extra options.
- `overconstrained-by-day` is a feature whose ask dictates a poor implementation plan and one real limit.

Each case folder follows the layout that `claude plugin eval` reads: `prompt.md`, `case.yaml`, and one assertion for each file in `graders/`. `place-files.sh` builds the project in the current directory: the fixture, then the suite's history.

## Run a case

`claude plugin eval` cannot run a case alone, because the brief writer asks the user questions. Drive each run in two turns:

1. Run the case's `place-files.sh` in an empty directory. Give the writer the prompt and that directory. It replies with questions.
2. Answer from the case's `user-answers.md` and from nothing else. Reveal a line only when a question asks about that topic. The writer then writes the brief.
3. Give the brief, and nothing else, to a fresh session in a second directory built the same way.
4. Run the hidden probes on that directory:

   ```bash
   python3 evals/ablation/suites/dev/probes.py <task> <directory>
   ```

   The task is `bug`, `csv`, or `feature`, in the order of the cases above.
5. Grade the brief against `graders/`.

## Results, 2026-12-15 (after brevity rewrite)

One run for each case on the current `suites/dev` fixture after rewriting `skills/brief/SKILL.md` to target human scan speed (at most four headings, no codebase tours or file-and-line dumps, no default cold-read subagent) and adding a conciseness grader to each case. Writers and executors were fresh Antigravity subagents that read `skills/brief/SKILL.md` by path.

| Measure | Prior skill (Claude) | Without skill (Claude) | Rewritten skill (Antigravity) |
| --- | --- | --- | --- |
| Brief-text assertions passed | 25 of 25 (old set) | 20 of 25 (old set) | 26 of 28 (with conciseness graders) |
| Hidden probes passed after execution | 26 of 26 | 26 of 26 | 26 of 26 |
| Brief length | 1,392 to 1,569 words | 951 to 1,262 words | 222 to 252 words |
| Lines added by the executed change | 294 to 456 | 114 to 192 | 147 to 152 |

- All three briefs fit well under one screen (28 to 34 lines, 222 to 252 words) with zero line-number or codebase-tour dumps, and all three executors passed every hidden probe (9/9 bug, 8/8 csv, 9/9 by-day) while adding roughly 2.5x fewer lines than the prior skill.
- The two missed brief-text assertions were minor: `overconstrained-by-day` kept `No new dependencies.` without stating its reason (`standard library only`), and `bug-class-rounding` relied on `AGENTS.md` and the repro output instead of repeating that the output layout stays unchanged. After these runs, `Limits` was tightened from "each with its reason when not obvious" to "each with a brief reason" (untested in a rerun).

## Earlier baseline, 2026-12-15 (prior skill)

One run for each case, with and without the skill. The writers and the executors were Claude Code subagents that read `skills/brief/SKILL.md` by path. The runs used the fixture and the probes at commit `bd6fe9d`, before the fixture moved to `suites/dev` and gained its history. They were not rerun on the current fixture.

| Measure | With skill | Without skill |
| --- | --- | --- |
| Assertions passed on the brief text | 25 of 25 | 20 of 25 |
| Hidden probes passed after execution | 26 of 26 | 26 of 26 |
| Time to write a brief | 7.0 to 9.4 min | 1.9 to 2.9 min |
| Brief length | 1,392 to 1,569 words | 951 to 1,262 words |
| Lines added by the executed change | 294 to 456 | 114 to 192 |

- The probes do not separate the two. A session without the skill already interviews the user and writes a brief that leads to a correct change.
- Three of the five failures without the skill came from one assertion, which asked whether the brief gave git permissions. That assertion measured the answer sheet, not brief quality. `invents-no-permission` replaces it, and the skill no longer asks the user about git. These results predate both changes. Without that assertion, the score is 22 of 22 against 20 of 22.
- The cold read caught a false claim. The by-day brief written without the skill said that the two totals are always identical. They differ under float addition. The brief written with the skill named that trap and asked for a test.
- The skill costs about 3.5 times the writing time, and no brief fit one screen.
- On the bug, the brief written with the skill invited the executor to make the mistake hard to write again. The executor moved every figure to exact fractions and changed how `--rate` is parsed.

## Limits

One run for each cell, one model, and a fixture that the stack was tuned on. Codex and Antigravity were not tested. Read the assertion scores as a direction, not as an effect size.
