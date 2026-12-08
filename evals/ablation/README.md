# Ablation eval

yastack runs inside other people's code projects, so this eval does not task yastack itself. It
installs three variants of the plugin into a seeded code project (`fixture/`, a small Python CLI)
and runs fresh, isolated Claude Code sessions against two tasks. Hidden probes and a blinded judge
from another vendor grade the result.

- **A** is the full stack, invoked as `/yastack <task>`.
- **B** is the `principles` skill alone, with a plain prompt.
- **C** has no skills, with a plain prompt.

The variants differ only under `skills/`. The fixture's `CLAUDE.md` is the same in every condition.
`PREREGISTRATION.md` holds the tasks, the score, and the prune rule. Change it, and commit it,
before you run.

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

- **A** is the stack at `rev` (`skills/` from `git archive`), invoked as `/yastack <task>`, effort
  `high`.
- **C** has no skills, with a plain prompt, effort `high`.
- **X** has no skills, with a plain prompt, effort `xhigh`.

`WORK` is required and holds one batch: the fixture repo, plugin variants, one directory per run,
`meta.json`, and `results.json`. Put it on disk, never under `/tmp` (a small tmpfs), and give each
batch its own directory, for example `~/dev/personal/yastack-overnight/work/<name>`.

```bash
WORK=~/dev/personal/yastack-overnight/work/main-1 evals/ablation/ablate.sh [rev] [reps]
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
W=~/dev/personal/yastack-overnight/work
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
(1), blinded Codex judge (2). Raw grades are in `results-2026-12-04.json`.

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
asked behavior and lists new surface as proposals. Raw grades are in `results-2026-12-05.json`.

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

Raw grades are in `results-2026-12-05b.json`.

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
