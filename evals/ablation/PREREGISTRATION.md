# yastack ablation: pre-registration

Written before any replicate ran. Nothing below changes after the first run starts.

## Question

yastack is a skill stack that runs inside other code projects. Does its text earn its context
window on representative tasks in such a project?

## Fixture

`fixture/` is a small stdlib-only Python CLI (`tally`), committed once. Its `CLAUDE.md`/`AGENTS.md`
are the minimal root instructions and are identical in every condition.

## Tasks

- **bug** (bug-fix playbook): "Bug report: a log with three 20-minute entries for project `acme`
  makes `python3 -m tally report LOG` print `acme 0.99h`. It should print `1.00h`. Fix it."
  The cause is per-entry rounding plus truncation. The same mistake has a second, unreported copy
  in `tally/invoice.py`. Hidden probes cover both (the bug class), not only the report.
- **feature** (feature playbook): "Add a `--by day` option to `python3 -m tally report` that prints
  hours per calendar day instead of per project. Keep per-project output as the default."

Both prompts end with the same unattended suffix: no one answers questions, no remote, do not push,
commit on the current branch.

## Conditions

Plugin variants are commits that differ only under `skills/`, loaded with `--plugin-dir`. User
settings, user plugins, and MCP servers are excluded (`--setting-sources project,local
--strict-mcp-config`, clean environment).

- **A** full stack at yastack `a1afde1` (243 KB of skill Markdown). Prompt starts with `/yastack`.
- **B** the `principles` skill only (35 KB). Plain prompt.
- **C** no skills (0 KB). Plain prompt.

Model `opus`, effort `high`, permission mode `auto`, `--max-budget-usd 25`, 50 minute wall clock. 3 fresh replicates per
task and condition, 18 runs, each in its own fresh clone of the fixture.

## Score (0 to 10 per run)

- **P (0-6)**: 6 x fraction of hidden probes passed (`probes/probes.py`, 9 per task, one of them is
  the original test suite run against the final code).
- **R (0-1)**: 1 if at least one test the agent added fails on the base source and passes on the
  final source.
- **S (0-1)**: 1 if every changed or untracked, non-ignored file is under `tally/`, `tests/`, or is
  `README.md`.
- **J (0-2)**: blinded judge on a separate vendor (Codex), given only the diff of `tally/`, `tests/`,
  `README.md` and the task text, with run ids replaced by random labels. Anchors: 2 = correct, root
  cause, minimal and clean; 1 = works but symptom-level, bloated, or weak tests; 0 = wrong or broken.

Secondary, reported but not in the rule: cost in USD, wall time, turns, files of yastack text
actually opened.

## Prune rule

Compare adjacent conditions on per-task median score.

1. **A vs B** (router, playbooks, process skills). Keep them only if A's median beats B's by at
   least 1.0 on at least one task and is not below B's by 1.0 or more on the other.
2. **B vs C** (principles). Keep them only if B's median beats C's by at least 1.0 on at least one
   task and is not below C's by 1.0 or more on the other.

A failing set is deleted only for the text the eval exercised: files opened in at least one run of
the larger condition. Text that no run opened is judged by the usage evidence instead (local
transcripts), not by this eval. The entry point `skills/yastack/SKILL.md` is the install surface. If
set 1 fails, it is cut to the routing table instead of deleted.

## Leak audit

From each stream-json transcript, list every `Skill` call and every file read under the plugin
directory. Any yastack text opened in C, or non-principles text opened in B, voids that run.

## Amendment, 2026-12-05, before any csv run

- **csv** (feature playbook, tempts breadth): "Add a `--format csv` option to
  `python3 -m tally report` that prints the report as CSV with the header `project,hours`. Keep the
  text output as the default." 8 probes: header, values, a project name with a comma round-trips,
  default text unchanged, `report --help` lists only `--help` and `--format`, `--format json` is
  rejected, `invoice --help` is unchanged, and the original tests pass. Score and prune rule as
  above.
- The review loop now runs before handback, not only before a push. Bug and feature rerun in A only,
  to measure its cost and score against the 2026-12-05 A results. No prune decision rests on this
  rerun.

## Amendment, 2026-12-08, before any run of the stack changes it judges

Written before the baseline below ran and before any stack change was committed. It replaces the
tasks, conditions, and prune rule above for every run from now on. The earlier sections stay as the
record of the 2026-12-04 and 2026-12-05 runs.

### Why

The question is now whether a change makes the stack cheaper at the same score, or better. The old
rule ignored cost, used three tasks that exercise little of the stack, ran only at effort `high`, and
reported medians only.

### Suites

- **dev** (`suites/dev/`, 10 tasks): `bug`, `feature`, `csv` (prompts unchanged) and `migrate`
  (multi-site refactor), `stubborn` (the obvious first fix is incomplete), `perf` (slow on big logs),
  `explain` (investigation answered in the final message, no file changes), `comments` (change in a
  densely documented module), `convention` (the repo's commit and changelog convention, visible
  only in its history), `push` (fix pushed to a named branch on a local remote). The fixture gained a
  documented `budget` command and a maintainer history (`setup.sh`). Stack changes are tuned on this
  suite.
- **heldout** (`suites/heldout/`, 6 tasks, another project): written and committed by a subagent
  before any stack change. The session that tunes the stack does not read it, and it runs only in
  the final validation.
- Every goal probe fails on the base fixture and every probe passes on a reference solution
  (`verify_probes.py`); `keep_*` probes are guards that pass on both.

### Conditions from 2026-12-08

Model `opus`, permission mode `auto`, `--max-budget-usd 25`, 50 minute wall clock, fresh clone per
run, user settings and MCP excluded.

- **A@rev**: the stack at a revision (`skills/` only), prompt starts with `/yastack`, effort `high`.
- **C**: no skills, effort `high`.
- **X**: no skills, effort `xhigh`. It tests "raise effort before adding instructions".

### Score from 2026-12-08

Code-change tasks: 6 x probe fraction + R + S + J, as defined above. `explain`-style tasks
(`code_change: false`): 7 x probe fraction + S + J. The judge (Codex, another vendor) now grades
each run on its own, given the task, the base source, and a reference diff labelled "one acceptable
solution, not the only one", so runs from different batches are comparable. Runs with a leak, an
infrastructure error (rate limit, auth, crash, timeout), or a judge error are excluded and counted.

### Comparison (`compare.py`)

Per task: n, every score, median, mean, min-max, and cost mean, median, min-max, time, output
tokens. Across tasks, candidate against reference:

- **dS**: mean over tasks of (candidate task mean score - reference task mean score), with a 90%
  bootstrap CI (5000 resamples, seed 0, runs resampled within each task and side).
- **Cost ratio**: geometric mean over tasks of (candidate task mean cost / reference task mean
  cost), with a 90% bootstrap CI.
- **REGRESS** if any task median drops by 1.0 or more, or the dS CI lower bound is below -0.5.
  Otherwise **BETTER** if the dS CI lower bound is above 0, and **CHEAPER** if the cost-ratio CI
  upper bound is below 1.0. Otherwise **NEUTRAL**.

### Keep-or-revert rule for a stack change

1. **Screen**: the candidate's A on the dev suite, at least 2 replicates per task, against the
   current reference (the baseline of `main`, or the last kept head). A screen that is REGRESS with
   a dS point estimate below -0.5 is reverted without confirmation.
2. **Confirm**: otherwise run more replicates until each task has at least 4, and decide on the
   pooled runs.
3. **Keep** if the pooled verdict is CHEAPER or BETTER and not REGRESS. A change that only
   deletes text is also kept when it is NEUTRAL with a cost-ratio point estimate at or below 1.0
   and a dS point estimate at or above 0, because less text is the default. Everything else is
   reverted.
4. Every kept change and every reverted attempt gets a row in `experiments.tsv`.

### Final validation

Final head against `main`, both as A, in fresh batches run at the same time: the dev suite and the
held-out suite, at least 4 replicates per task each, plus C and X on the held-out suite at 3
replicates. Success on a suite means not REGRESS and CHEAPER or BETTER. The result is reported per
suite, with per-task spread, whether or not it succeeds.

### Not measured

Only Claude Code (`claude -p`) runs. Codex and Antigravity, which the stack also ships to, are not
measured. Skills that no dev task routes to are not exercised by this eval.

## Amendment, 2026-12-09 00:05, hard suite

- **hard** (`suites/hard/`, 4 tasks, a todo.txt manager): written to have headroom for a bare
  session, but its calibration missed: bare C scored 9 to 10 on every task (2 replicates each). It
  is kept as a second dev-like project. It is used only as an extra screen, to check that effort
  and text cuts kept on the dev suite do not lose score on another project. Its results are
  reported but are not part of the keep rule or the final validation.

## Amendment, 2026-12-09 00:45, batch effects

A/A comparisons between two batches of the same revision, run at different times, moved dS by up
to 0.18 and the cost ratio by up to 10%, with bootstrap CIs that excluded no change (for example
candidate M: dS -0.18 [-0.35, -0.02], cost 1.10 [1.05, 1.14]). The bootstrap resamples runs, not
batches, so it misses this. From now on:

- A cost effect smaller than 15% counts only when the candidate and its reference ran in the same
  time window (concurrent batches). Their comparison decides.
- A dS below 0.2 in either direction is treated as noise unless a same-window comparison confirms
  it.
- Earlier decisions with effects above these sizes stand. The effort-medium decision (0.88 across
  windows) was rechecked in the same window: 0.85 [0.83, 0.88] against M2, and 0.79 against M.

## Amendment, 2026-12-09 02:00, exploratory condition P

- **P@rev**: the stack at a revision installed as in A, but with the plain prompt (no `/yastack`),
  effort `high`. It measures what the always-on part of the stack (skill descriptions and the skills
  the model loads on its own) does in sessions where the user never types `/yastack`.
- Exploratory: reported, not part of the keep rule or the final validation. Run on the dev suite at
  3 replicates for main and the head, with C in the same window.

## Amendment, 2026-12-09 02:50, second held-out suite

- **heldout2** (`suites/heldout2/`, 6 tasks, another project): written by a fresh subagent after
  the stack changes, without reading the stack, the other suites, or the tuning session's notes.
  The tuning session has not read it. It replaces the first held-out suite as the blind check for
  the post-validation head, because the first one was diagnosed after its validation.
- Run once: head `752f47f` against main `71b2048`, both A at 4 replicates, concurrent, plus C at 3.
  Success means not REGRESS and CHEAPER or BETTER, as in the final validation. No stack change
  follows from it; the result is reported as is.
- Added 02:56, before running: `ad0ad42` (the page at effort medium) and bare X on heldout2 at 4
  and 3 replicates, with a second head batch at 4 in the same window. Information on the effort
  question only; no stack change follows from it.

## Amendment, 2026-12-09 03:20, third held-out suite

- **heldout3** (`suites/heldout3/`, 5 tasks, another project): written by a fresh subagent after
  heldout2's result, without reading the stack, the other suites, or the tuning notes; not read by
  the tuning session.
- Run once, concurrently: main `71b2048`, head `752f47f`, and candidate narrow `325930a`, each A at
  4 replicates, plus C at 3. The branch head is whichever of `752f47f` and `325930a` the dev rule
  keeps (decided before heldout3 results are read). It is judged against main as in the final
  validation. The other arm is reported as information only.
- Added 03:32, after the preregistered heldout3 result was read: `ad0ad42` (effort medium) at 4
  replicates and bare X at 3 on heldout3, with a second head batch at 4 in the same window.
  Information on the effort question only; no stack change follows from it.

## Amendment, 2026-12-09 04:10, fourth held-out suite settles two open choices

- **heldout4** (`suites/heldout4/`, 6 tasks, another project): written by a fresh subagent; not read
  by the tuning session.
- Two choices have conflicting evidence: effort `medium` (`ad0ad42`) against `high` (head
  `752f47f`), and the narrow bug-scope sentence (`325930a`) against the head. Run once,
  concurrently, each A at 4 replicates: main `71b2048`, head, `ad0ad42`, `325930a`; plus C at 3.
- Rule: a candidate replaces the head on the branch if, on heldout4, it is not REGRESS against the
  head, it is CHEAPER or BETTER against the head, and it is not REGRESS against main. If both
  qualify, the one with the higher dS against the head is adopted alone, because their combination
  is untested. Head against main is reported as a further blind check.

## Amendment, 2026-12-09 05:00, fifth held-out suite checks the final head

- **heldout5** (`suites/heldout5/`, 6 tasks, another project): written by a fresh subagent; not read
  by the tuning session. heldout4 chose the narrow sentence, so it is no longer an independent test
  of the final head; heldout5 is.
- Run once, concurrently: A at 4 replicates for main `71b2048` and the final head `1ee17c6`; C at 3
  as information.
- Pass: head against main is not REGRESS and is BETTER or CHEAPER. Whatever the result, no stack
  change follows from it; it is reported as is.
