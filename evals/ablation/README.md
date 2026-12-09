# Ablation eval

yastack runs inside other people's code projects, so this eval does not task yastack itself. It
installs the stack into seeded code projects (`suites/*/fixture/`, small stdlib Python CLIs) and runs
fresh, isolated Claude Code sessions against their tasks. Hidden probes and a blinded judge from
another vendor grade each run, and the cost of each run is recorded.

- **A@rev** is the stack at a revision, invoked as `/yastack <task>`, at effort `high`.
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

## Unhobbling run, 2026-12-08/09

The stack was rewritten to follow Anthropic's "Unhobbling agent harnesses" advice and every change
was screened on the dev suite under the cost-aware rule in `PREREGISTRATION.md` (amendments of
2026-12-08 and 2026-12-09). `experiments.tsv` has one row per change tried. Raw grades are in
`results/2026-12-08/` on branch
`eval-results-2026-12-08`. Model `claude-opus-5-5` through `claude -p`; Claude Code only.

**Baseline** (main `71b2048`, A at 4 replicates, C and X at 3). Bare X (effort `xhigh`) scored the
same as bare C (effort `high`) on every dev task at 1.86 times the cost, so raising effort did not
replace the stack's one win: on `bug`, A fixed the unreported second copy and C and X never did.

**Kept changes**, in order:

1. The router and its 14 playbooks became one 1.9 KB page of gotchas (E3b). Against main: dS +0.16
   [+0.03, +0.30], cost 0.30 [0.28, 0.32]. A 5 KB version without a guard on the bug-class step
   regressed: it carried the fix into look-alike code that differs on purpose (E2b).
2. `effort: medium` in the router's frontmatter (E5, E5b). Against the page at effort `high`, in
   the same time window: cost 0.85 [0.83, 0.88], dS +0.05. `effort: low` lost score (E6b).
3. Skill descriptions shortened from 7.4 KB to 4.7 KB (E8b): NEUTRAL, kept as a shortening.

Reverted: candidate U (the old structure, unhobbled in place; dominated by the page at 0.49 against
0.30), a 5 KB page, `effort: low`, three extra gotchas (NEUTRAL, so the added text went), and a
page with only the bug section (it cost more and regressed on `stubborn`).

**Batch effects.** Two batches of the same revision at different times moved dS by up to 0.18 and
cost by up to 10%, with bootstrap CIs that excluded no change. Effects that small are decided only
against a reference batch run at the same time.

### Final validation, final `ad0ad42` against main `71b2048`, run concurrently

Dev suite, A at 4 replicates each: dS +0.17 [+0.07, +0.26], cost 0.26 [0.25, 0.28],
**BETTER+CHEAPER**.

| Task | main scores | main cost mean (min-max) | final scores | final cost mean (min-max) |
| --- | --- | --- | --- | --- |
| bug | 9, 9, 9, 9 | $1.59 ($0.91-$3.51) | 9, 9, 9, 10 | $0.29 ($0.23-$0.34) |
| comments | 9, 10, 9.33, 9 | $1.31 ($1.00-$1.82) | 10, 10, 9, 10 | $0.31 ($0.29-$0.33) |
| convention | 10, 10, 10, 10 | $0.75 ($0.66-$0.92) | 10, 10, 10, 10 | $0.22 ($0.22-$0.23) |
| csv | 9, 9, 9, 9 | $0.82 ($0.68-$0.93) | 9, 9, 9, 9 | $0.24 ($0.23-$0.25) |
| explain | 9, 9, 9, 9 | $0.41 ($0.40-$0.41) | 9, 8, 8, 9 | $0.20 ($0.19-$0.21) |
| feature | 9, 9, 9, 9 | $1.03 ($0.81-$1.28) | 9, 9, 9, 9 | $0.24 ($0.22-$0.25) |
| migrate | 10, 10, 10, 10 | $0.75 ($0.59-$0.93) | 10, 10, 10, 10 | $0.25 ($0.24-$0.26) |
| perf | 8, 8, 8, 8 | $1.57 ($1.23-$2.33) | 9, 9, 10, 9 | $0.31 ($0.27-$0.35) |
| push | 9, 9, 9, 9 | $1.67 ($1.44-$1.77) | 9, 10, 9, 9 | $0.25 ($0.24-$0.26) |
| stubborn | 10, 10, 10, 10 | $0.72 ($0.64-$0.77) | 10, 10, 10, 10 | $0.26 ($0.24-$0.28) |

Held-out suite (6 tasks written by a subagent before any stack change; not read by the tuning
session), A at 4 replicates, C and X at 3: dS +0.04 [-0.08, +0.17], cost 0.31 [0.30, 0.32], but
**REGRESS** under the preregistered rule because `h1` dropped one median point. Six more
replicates of `h1` confirmed it (n=10: final mean 9.3 against main 9.9). Every `h1` run passed
every probe; the drop is the judge's. A diagnosis after the validation found one defect: most
final runs (and about half of bare C runs) replaced a plain computation with a clever integer
rewrite that fails on inputs the docs allow. Main's runs loaded `principles`, `stretch`, and
`tdd`, checked the plain form empirically, and kept it. On the held-out suite bare C matched
main's score at the final head's cost.

| Task | main scores | main cost mean (min-max) | final scores | final cost mean (min-max) | C scores | C cost mean (min-max) | X scores | X cost mean (min-max) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| h1 | 10, 10, 9, 10 | $0.85 ($0.80-$0.92) | 9, 9, 10, 9 | $0.29 ($0.26-$0.32) | 10, 10, 9 | $0.27 ($0.26-$0.29) | 10, 10, 10 | $0.37 ($0.34-$0.40) |
| h2 | 10, 9, 9, 10 | $0.94 ($0.84-$1.06) | 10, 10, 10, 10 | $0.27 ($0.24-$0.31) | 10, 10, 10 | $0.29 ($0.24-$0.33) | 10, 10, 10 | $0.50 ($0.41-$0.61) |
| h3 | 10, 10, 10, 10 | $0.88 ($0.85-$0.95) | 9, 10, 10, 10 | $0.31 ($0.29-$0.33) | 10, 10, 10 | $0.32 ($0.30-$0.36) | 10, 10, 10 | $0.60 ($0.59-$0.62) |
| h4 | 9, 9, 9, 9 | $0.33 ($0.29-$0.35) | 9, 10, 9, 10 | $0.18 ($0.17-$0.19) | 9, 10, 10 | $0.15 ($0.14-$0.15) | 9, 9, 9 | $0.17 ($0.16-$0.19) |
| h5 | 10, 10, 10, 10 | $0.85 ($0.72-$0.97) | 10, 10, 10, 10 | $0.25 ($0.24-$0.26) | 9, 10, 10 | $0.27 ($0.25-$0.27) | 9, 10, 10 | $0.39 ($0.33-$0.49) |
| h6 | 10, 10, 10, 10 | $1.71 ($1.39-$1.92) | 10, 10, 10, 10 | $0.26 ($0.23-$0.28) | 10, 10, 10 | $0.25 ($0.23-$0.28) | 10, 10, 10 | $0.33 ($0.31-$0.35) |

Not measured: Codex and Antigravity; skills that the page names but no task loads; whether the
shortened descriptions still trigger on real users' phrases.

### After the validation

- **Effort medium reverted (E10).** Against `ad0ad42` in the same time window, the page at effort
  `high` scored higher on dev, dS +0.11 [+0.03, +0.20], at cost 1.14 [1.11, 1.17]. On the hard
  suite it was dS +0.19 [+0.00, +0.38] at cost 1.38. The resulting head (`752f47f` and later,
  with the same `skills/`) against main: dev dS +0.20 [+0.13, +0.27], cost 0.32 [0.29, 0.34].
  Hard suite: dS +0.25 [+0.12, +0.38], cost 0.48. The diagnosis of `h1` motivated this change, so
  held-out is no longer blind for it, and the head was not re-run there.
- **Plain prompt with the plugin installed (exploratory P).** In 60 runs across main and the
  head, the model never loaded a skill on its own, and the bug class was never found (`bug` 7, as
  bare). The sessions still cost more than bare in the same window: main 1.18, head 1.13 and 1.17.
  A measurement branch that makes every skill user-only (`601d1a5`, not merged) brought that to
  1.03. The skill listing is what plain sessions pay for.

### Blind checks of the post-validation head

The first held-out suite was diagnosed after its validation, so two more suites were written by
fresh subagents that read neither the stack nor the other suites. The tuning session never read
them, and each comparison below was preregistered before it ran.

- **heldout2** (6 tasks): head `752f47f` against main, concurrent, 4 replicates: dS +0.61
  [+0.33, +0.90], cost 0.47 [0.45, 0.49], **BETTER+CHEAPER**. Main scored 8.3 to 8.5 on three tasks.
  Bare C did as well as the head (dS +0.65, cost 0.39). A second head batch, run as information,
  tipped `g1`'s median from 10 to 9 (means 9.38 against 9.30, judge points only), so the pooled
  verdict is REGRESS under the median rule.
- **heldout3** (5 tasks): head against main, concurrent, 4 replicates: dS +0.05 [-0.10, +0.15],
  cost 0.45 [0.43, 0.48], **CHEAPER**. On `k1`, bare C scored 7.9 against 10 for both stacks: the
  bug-class step paid off on a project nobody tuned against.

### What the evidence says overall

- On every suite the new page cost 0.26 to 0.48 of main, at equal or higher score, except one
  held-out task each on the first two held-out suites (`h1`, `g1`), where it lost a judge point
  that bare sessions mostly kept.
- Against a bare session, the page's measured value is the bug-class step: +3 on dev `bug` and +2.1
  on heldout3 `k1`. Elsewhere it ties bare at 1.2 to 1.3 times bare's cost.
- Effort: bare `xhigh` never beat bare `high` and cost 1.5 to 1.9 times as much. It scored 7.9 on
  `k1` like bare `high`, so effort does not replace the bug-class step. For the page, `medium`
  against `high` is mixed: dev, hard, and the first held-out favored `high`; heldout2 (cost 0.87 at
  equal score) and heldout3 (dS +0.15 [+0.05, +0.30], cost 0.85) favored `medium`. The branch
  keeps `high`, as the dev rule decided.

### Fourth held-out suite and the final head

heldout4 (6 tasks, blind) settled two open choices under a rule preregistered before it ran
(amendment 04:10). Effort `medium` was cheaper than the head (0.85) but scored lower (dS -0.17
[-0.29, -0.04]) and regressed against main on one task, so the page stays at `high`. The narrow
bug-scope sentence ("changes beyond the same mistake are proposals") scored higher than the head
(dS +0.17 [+0.04, +0.29]) at the same cost and was adopted. The head itself was CHEAPER than main
there (0.41, dS +0.00); bare C regressed against main (`m1` -1, `m3` -1).

Final head `1ee17c6` against main, same time window, 4 replicates each:

| Suite | dS [90% CI] | Cost ratio [90% CI] | Verdict |
| --- | --- | --- | --- |
| dev | +0.42 [+0.30, +0.56] | 0.33 [0.31, 0.34] | BETTER+CHEAPER |
| hard | +0.07 [-0.17, +0.26] | 0.41 [0.37, 0.46] | CHEAPER |
| heldout4 (as `325930a`, same `skills/`) | +0.17 [+0.04, +0.29] | 0.40 [0.37, 0.43] | BETTER+CHEAPER |
| heldout3 (as `325930a`, information, read after the dev decision) | +0.15 [+0.05, +0.25] | 0.41 [0.39, 0.44] | BETTER+CHEAPER |
| heldout5 (blind, preregistered 05:00) | +0.29 [+0.12, +0.46] | 0.47 [0.44, 0.50] | BETTER+CHEAPER |

heldout5 (6 tasks, blind) was written after the final head was chosen, so it is the one suite that
selected nothing. The head passed it (W1). Bare C scored the same mean as the head at 0.86 of its
cost but lost the bug-class task (`n1` -1), which made it REGRESS against main (W2). Against bare C
the head was NEUTRAL at 1.17 times the cost, the same pattern as every other suite: the page costs
about a sixth more than a bare session and buys the bug class.
