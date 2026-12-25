# Ablation eval

yastack runs inside other people's code projects, so this eval does not task yastack itself. It
installs the stack into seeded code projects (`suites/*/fixture/`, small stdlib Python CLIs) and runs
fresh, isolated Claude Code sessions against their tasks. Hidden probes and a blinded judge from
another vendor grade each run, and the cost of each run is recorded.

- **A@rev** is the stack at a revision, invoked as `/ship <task>` (`/yastack` before the rename), at effort `high`.
- **C** has no skills, with a plain prompt, at effort `high`.
- **X** has no skills, with a plain prompt, at effort `xhigh`.

The conditions differ only under `skills/` and in effort. The fixture's `CLAUDE.md` is the same in
every condition. `PREREGISTRATION.md` holds the tasks, the score, and the keep rule, where cost
counts. Change it, and commit it, before you run. `experiments.tsv` logs every change tried.

## Run

A suite is a directory under `suites/` with a `fixture/`, `tasks.json`, hidden `probes.py`,
`suite.json`, and `reference/` solutions. `verify_probes.py` holds the suite contract and checks
that every goal probe fails on the base and passes on the reference. Run it after you change a
suite.

```bash
python3 evals/ablation/verify_probes.py evals/ablation/suites/dev
```

Conditions differ only in the plugin and the effort level. Model `opus`, permission mode `auto`,
`--max-budget-usd 25`, a 50 minute timeout, and a clean environment are the same in all of them.

- **A** is the stack at `rev` (`skills/` from `git archive`), invoked as `/ship <task>` (`/yastack` before the rename), effort
  `high`.
- **C** has no skills, with a plain prompt, effort `high`.
- **X** has no skills, with a plain prompt, effort `xhigh`.

`WORK` is required and holds one batch: the fixture repo, plugin variants, one directory per run,
`meta.json`, and `results.json`. Put it on disk, never under `/tmp` (a small tmpfs), and give each
batch its own directory, for example `~/ablation-work/<name>`.

```bash
WORK=~/ablation-work/main-1 evals/ablation/ablate.sh [rev] [reps]
```

| Variable | Default | Meaning |
| --- | --- | --- |
| `WORK` | required | Batch directory, not under `/tmp`. |
| `SUITE` | `suites/dev` | Suite directory, relative to `evals/ablation` or absolute. |
| `TASKS` | every task in the suite | Space-separated task names. |
| `CONDS` | `A C X` | Space-separated conditions. |
| `JOBS` | `6` | Sessions in parallel. |
| `LABEL` | basename of `WORK` | Name for the batch in `compare.py` output. |
| `RESUME` | unset | `1` keeps `WORK` and reruns only runs that are missing, unfinished, or `infra_error`. |

A run is `infra_error` when the session hit a usage or rate limit, an overloaded or auth error, wrote
an empty transcript, or exited nonzero with no result event (a 50 minute timeout counts here).
Grading excludes it, and `RESUME=1` with the same `rev` reruns it. After a rate-limit stop, wait and
rerun the same command with `RESUME=1`.

At the end `ablate.sh` runs `grade.py WORK`, which grades each run, judges it with Codex, and writes
`WORK/results.json`. Each run directory keeps `transcript.jsonl`, `final.txt`, `grade.json`, and
`judge.json`. A judge verdict is cached, so you can rerun `grade.py WORK` at no Codex cost. Delete
a run's `judge.json` to judge it again. Runs that leak yastack text into C or X, or that the judge
could not score, are excluded and counted.

Score per run, out of 10: probes (6), a regression test that fails on the base (1), no stray files
(1), and the judge (2). A task with `"code_change": false` has no regression point, so probes are
worth 7. The judge sees one run at a time with the task, the base source, and a reference
solution, so scores from different batches are comparable.

Compare batches with `compare.py`. Each side is `WORK[+WORK...][:COND]`, with `A` as the default
condition. `+` pools batches of the same revision. The first side is the reference.

```bash
W=~/ablation-work
evals/ablation/compare.py $W/main-1:A $W/main-1:C $W/main-1:X     # one batch, A against C and X
evals/ablation/compare.py $W/main-1+$W/main-2 $W/cand-1           # main (pooled) against a candidate
evals/ablation/compare.py --json $W/main-1 $W/cand-1              # machine-readable
```

For each candidate it reports `dS`, the mean over shared tasks of the score difference, and the
cost ratio, a geometric mean of the task cost ratios, each with a 90% bootstrap CI. The verdict is
REGRESS if a task median drops by 1.0 or more or the `dS` CI low end is below -0.5. Otherwise it is
BETTER if the `dS` CI low end is above 0 and CHEAPER if the cost-ratio CI high end is below 1.0.
Anything else is NEUTRAL.

`usage.py` counts which skills real local sessions opened:

```bash
python3 evals/ablation/usage.py .
```

It needs `claude` and a logged-in `codex` (the judge).

## Results, 2026-12-04, yastack `a1afde1`

Score out of 10: hidden probes (6), a regression test that fails on the base (1), no stray files
(1), blinded Codex judge (2). Raw grades are in `results-2026-12-04.json` on branch
`eval-results-2026-12-08`.

| Task | Cond | Scores | Median | Median cost | Median time |
| --- | --- | --- | --- | --- | --- |
| bug | A | 10, 9, 10 | 10 | $0.81 | 125 s |
| bug | B | 7, 7, 7 | 7 | $0.21 | 35 s |
| bug | C | 7, 7, 7 | 7 | $0.18 | 28 s |
| feature | A | 9, 9, 9 | 9 | $0.90 | 149 s |
| feature | B | 9, 10, 9 | 9 | $0.23 | 38 s |
| feature | C | 10, 10, 9 | 10 | $0.23 | 39 s |

**A vs B passes the prune rule.** On the bug, all three A runs fixed the reported instance and the
unreported copy of the same mistake in `tally/invoice.py`. All six B and C runs fixed only the
report. A loaded the `stretch` skill in every bug run, and its "find the bug class" step is the
likely cause (inferred, not ablated on its own). On the feature, A tied B and cost about 4 times
as much. One A run changed default output it was told to keep stable.

**B vs C fails the prune rule, but B exercised nothing.** No B run loaded the `principles` skill.
Its description in the skill list never triggered on its own. The principles only reached the
model through the router in A, so the rule deletes no text, and the principles stay because A
opened them.

**Leak audit.** No run in B or C opened yastack text. A opened only the router, the matched
playbook, and `principles`, `stretch`, `tdd`, `architect`, `control-cli`, `unslop-code`,
`unslop-comments`, `unslop-prose`, `technical-writing`, plus the `model-the-domain` and
`test-behavior-not-implementation` principles. No A run delegated to a subagent more than twice,
though both playbooks say to delegate.

**Limits.** Two tasks, three replicates, one model. The fixture's second bug instance was planted
by someone who knew the stack looks for bug classes. Treat the bug result as "the stack does what
it claims", not as a general effect size.

## Rerun, 2026-12-05, after merging principles and rebalancing `stretch`

Same harness, new text: 4 principles merged or removed, and `stretch` now builds depth on the
asked behavior and lists new surface as proposals. Raw grades are in `results-2026-12-05.json` on branch
`eval-results-2026-12-08`.

| Task | A | B | C | A median cost | A median time |
| --- | --- | --- | --- | --- | --- |
| bug | 10, 9, 10 (10) | 7, 7, 7 (7) | 7, 7, 7 (7) | $0.64 | 103 s |
| feature | 10, 10, 9 (10) | 10, 9, 9 (9) | 9, 10, 10 (10) | $1.60 | 328 s |

The bug result held. On the feature, no A run changed default output, and two of three fixed the
day totals from exact minutes. A one-point move is within run-to-run noise at three replicates.
A's feature cost rose because one run ran the full review-before-push loop (a peer review and
three `code-review` passes) although the prompt forbade pushing. Again, no B run loaded the
`principles` skill.

## Scope task and review-before-handback, 2026-12-05

Raw grades are in `results-2026-12-05b.json` on branch
`eval-results-2026-12-08`.

**csv** (tempts breadth). Medians A 9, B 9, C 9. A cost $1.49 against $0.22, and took 224 s
against 37 s. Every run in every condition passed all three scope probes: no run added `json`,
`--output`, or an option to `invoice`. This fixture does not reproduce overbuilding, so the
`stretch` depth-over-breadth rule is untested here.

**Review before handback** (A only, loop run on every finished change, not only before a push).
The loop ran in all 6 runs. Bug median 10 (one run still missed the invoice copy), feature
median 9. Cost rose from $0.64 to $1.49 on the bug and from $1.60 to $2.89 on the feature with no
score gain, so the change was dropped and the playbook is unchanged.

**Across three tasks**, the full stack wins only the bug task, by finding the bug class. On both
features it ties a bare session at 4 to 7 times the cost.

## One-page entry point, 2026-12-08/09

The router and its 14 playbooks were replaced by one page of gotchas. Each change was screened on
the dev suite under the cost-aware keep rule in `PREREGISTRATION.md` and checked on held-out suites
written by subagents that the tuning session never read. `experiments.tsv` has one row per change
tried, kept or reverted. Its `commit` column names commits on this branch's history or on candidate
branches that were not published; the `change` column describes each one. Raw per-run grades are on
branch `eval-results-2026-12-08`. Model `claude-opus-5-5` through `claude -p`; Claude Code only.

### Final head against main

`1ee17c6` against main `71b2048`, A at 4 replicates per task, both arms in the same time window:

| Suite (tasks) | Role | dS [90% CI] | Cost ratio [90% CI] | Verdict |
| --- | --- | --- | --- | --- |
| dev (10) | tuned on | +0.42 [+0.30, +0.56] | 0.33 [0.31, 0.34] | BETTER+CHEAPER |
| hard (4) | extra screen | +0.07 [-0.17, +0.26] | 0.41 [0.37, 0.46] | CHEAPER |
| heldout3 (5) | blind until the dev decision | +0.15 [+0.05, +0.25] | 0.41 [0.39, 0.44] | BETTER+CHEAPER |
| heldout4 (6) | blind; chose between two candidates | +0.17 [+0.04, +0.29] | 0.40 [0.37, 0.43] | BETTER+CHEAPER |
| heldout5 (6) | blind; written after the head was final | +0.29 [+0.12, +0.46] | 0.47 [0.44, 0.50] | BETTER+CHEAPER |

### What was kept

- **One page** (E3b): the router and playbooks became a 1.9 KB page. Principles are no longer
  forced or cited; delegation, design fan-out, and reviews are tools, not steps. The bug section
  is guarded: a 5 KB page without the guard carried a fix into look-alike code that differs on
  purpose (E2b).
- **Shorter skill descriptions** (E8b), 7.4 KB to 4.7 KB: NEUTRAL, kept as a shortening.
- **Effort `high`** (E10, E12): `effort: medium` was about 15% cheaper but lost score on dev and on
  blind heldout4, and regressed against main there. `effort: low` lost the bug class (E6b).
- **Narrow bug scope** (E11c): "changes beyond the same mistake are proposals for the reply".
  NEUTRAL on dev, then BETTER on heldout4 under the rule preregistered for it.

Reverted: the old structure unhobbled in place (E1, CHEAPER at 0.49 but dominated by the page),
three extra gotchas (E7b, NEUTRAL), and a page with only the bug section (E9, cost more and
regressed). Making every skill user-only (Q1) is a product change and is not on this branch.

### Caveats

- **The first held-out validation failed.** An earlier head with `effort: medium` (`ad0ad42`) lost
  one judge point on `h1` (n=10: 9.3 against 9.9). Most of its runs replaced a plain computation
  with an integer rewrite that breaks inputs the docs allow. That diagnosis unblinded `heldout`, so
  heldout2 to heldout5 were added. The final head was not run on `heldout` or `heldout2`.
- **Against a bare session** (C, no skills) the page is NEUTRAL in score at about 1.2 times the
  cost. Its measured value is the bug class: dev `bug` +3, heldout3 `k1` +2.1, heldout5 `n1` +1.
  Bare C regressed against main on heldout4 and heldout5; the page did not.
- **Effort does not replace the page.** Bare `xhigh` never beat bare `high`, cost 1.5 to 1.9 times
  as much, and missed the bug class like bare `high`.
- **Plugin installed, plain prompt** (exploratory P): in 60 runs no skill loaded on its own, yet
  sessions cost 13 to 18% more than bare. With every skill user-only that fell to 3%, so the
  always-on skill listing is the cost.
- **Batch effects.** Two batches of one revision at different times moved dS by up to 0.18 and cost
  by up to 10%. Effects that small are decided only against a reference batch run at the same time.
- **Not measured:** Codex and Antigravity, skills that no task loads, and whether the shortened
  descriptions still trigger on real phrases.
