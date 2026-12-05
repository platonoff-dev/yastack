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

```bash
evals/ablation/ablate.sh [rev] [reps]    # default HEAD, 3 replicates; WORK=/tmp/yastack-ablation
python3 evals/ablation/usage.py .        # which skills real local sessions actually opened
```

It needs `claude` and a logged-in `codex` (the judge). A full run is 18 sessions. It took under 10
minutes and about $8 at the API prices Claude Code reports.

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
