# team eval

Tests for the `team` and `t3-orchestrate` skills, and a trigger test for every skill that delegates. The main question was how the lead should work: as
a **pure** orchestrator that writes no code, or as a player-**coach** that does the small parts itself.
Both paragraphs are in `lead-modes/`. The skill ships with `coach.md`.

## Cases

Each folder has the prompt, the expected outcome, and one statement per file in `graders/`.

| Case | What it asks |
| --- | --- |
| `todo-release` | Four changes to one small CLI. They touch the same functions. |
| `marks-release` | Six changes to one small gradebook CLI |
| `both-release` | All ten in one repo, so two parts share no files |
| `decimal-curve` | A one-line fix. The right team is no team. |
| `stable-ids-asks` | Hides a decision about users' data files. The right move is to ask. |

`grade.py` runs hidden probes. They come from `evals/ablation/`, plus `joint.*` probes for the places
where two changes meet. `triggers.py` checks which messages load either skill.

## Run it

A lead must run as a T3 Code delegate, because `claude -p` has no T3 tools. A delegate can't be sent
to another project, so the fixture goes into this repo as a commit without parents.

1. Copy `skills/team` and `skills/t3-orchestrate` to a folder per lead mode, and put the paragraph
   from `lead-modes/` in section 3 of `team`.
2. Commit or set aside your changes. Run `mkbase.py both` on your branch, then
   `git checkout --detach <sha>`, and look at `git log` before you go on.
3. Start each lead with `delegate_task`, `isolation: "worktree"`, titled `<prefix> both coach 1`. The
   brief names the skill files to read and holds the text of `prompt.md`.
4. When the worktrees show in `git worktree list`, check out your branch again.
5. Collect and check triggers:

```bash
python3 evals/team/collect.py <prefix> --out ~/ablation-work/<name>
python3 evals/team/triggers.py --reps 2
```

`collect.py` reads T3 Code's state database, which has no stable schema. A run leaves a worktree and a
branch for the lead and for each worker.

## Results, 2026-12-28

Every lead and implementer was Claude Opus 5.6 at medium effort, and every verifier was GPT-6.3
Astra. **Solo** is one Opus session with the same request and no skill. Cost and time are averages,
delegates included.

| Case | coach | pure | solo |
| --- | --- | --- | --- |
| `todo-release` | 2 of 2, $3.13, 14 min | 2 of 2, $4.25, 16 min | 1 of 1, $0.76, 3 min |
| `marks-release` | 1 of 1, $2.27, 9 min | 1 of 1, $3.08, 12 min | 1 of 1, $0.64, 2 min |
| `both-release` | 3 of 4, $5.22, 16 min | 3 of 3, $5.85, 18 min | 2 of 2, $1.16, 4 min |

The counts are runs that passed every hidden probe. Solo passed them all, so the probes do not show
what a team buys. A blind GPT-6.3 Astra judge found more. It compared 14 of the results without
knowing who made them:

| Blind judge | coach (5) | pure (5) | solo (4) |
| --- | --- | --- | --- |
| Mean score out of 10 | 8.6 | 8.2 | 7.3 |
| Reproduced defects per run | 2.4 | 3.2 | 5.5 |

- **A team buys fewer subtle defects for four to five times the price.** In each case the solo results
  scored lowest. The skill is for work where such a defect is expensive.
- **Coach against pure is close.** Coach scored a little higher and cost less in every release case.
  Five judged runs each can't rule out chance.
- **Small tasks get no team.** Both leads fixed `decimal-curve` alone for about $0.35.
- **Asking had to be taught.** With the first text, both leads built `stable-ids-asks` without a
  question, for $5.73 and $7.00. With the current rule, 4 of 4 asked first, for $0.31 to $0.52.
- **A verifier passes the lead's misreading.** One coach contract let `list` output change although
  the request said output stays the same. The verifier saw only the contract, and 4 probes failed.
  The contract now opens with the request, and the verifier compares the two first. Of the three runs
  since, none repeated it.
- **Reports skip proof.** Only 5 of 13 team reports had a command or a comparison for every item. The
  Report section now asks for a table row per item. No run has tested that wording.
- **Triggers:** 32 of 32 in Claude Code, two repetitions. Codex and Antigravity were not tested.

Limits: one lead model, small projects, few runs, and one author for the skills and the cases. The
text changed between rounds. The judge and the verifiers are the same model, which may favor the
teams. Solo ran without the rest of the stack.

## Moving the other skills to delegates, 2026-12-28

`arena`, `interrogate`, and `auto-goal` used to reach other models through a CLI script and headless
runs. One run of each, on the `marks` project:

| Run | Old text | New text |
| --- | --- | --- |
| `interrogate`, uncommitted change with two seeded bugs | both found, 5 findings, 3 min | both found, 7 findings, 8 min |
| `arena`, a one-page design | three candidates from two vendors, 3 min | three candidates from three vendors, blind judge, 9 min |
| `auto-goal`, reachable | not run | met, by the lead alone |
| `auto-goal`, reachable, with a worker | not run | met in one round, checked by the lead |
| `auto-goal`, two tests that contradict each other | not run | reported as impossible, nothing faked |

- One seeded bug was in an untracked file. All three adversaries got it through the snapshot commit.
- Recorded cost was $1.88 and $1.89 for `interrogate`, and $1.69 and $1.94 for `arena`. Each total
  misses one model: the old text's Codex runs, and Gemini in the new ones.
- No `auto-goal` run needed a second round, so sending a failure back to the worker is not tested.
- Triggers, with five new prompts: 40 of 42 in Claude Code. "Keep going until the tests pass" does
  not load `auto-goal`. The agent does the work itself.
