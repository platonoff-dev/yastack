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
