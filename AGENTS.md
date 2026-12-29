# AGENTS.md

yastack is a personal stack of agent skills for T3 Code, shipped from one `skills/` tree to the agents it runs: Claude Code, Codex, and Antigravity CLI. Users run it inside their own code projects through two entry points: `/ship <task>` to get work done and `/hmt <idea>` ("help me think") to settle what to build, or whether to (`$` instead of `/` in Codex). `skills/ship/SKILL.md` is one short page of the gotchas a strong model would otherwise miss, per kind of task, and names the other skills as tools to use when a task is large or risky enough. `principles` is an index of short cross-cutting rules, each with its condition.

The remote is public. Nothing work-specific goes here: no employer systems, people, tickets, hostnames, or secrets.

## The gate

`pre-commit run --all-files` is the only gate. There is no CI. `scripts/check.py` enforces the stack's structure (manifests, frontmatter, user-only skills, playbook and principle indexes, reachability, links that stay inside one skill, product-text lints), and each error names its fix. When a rule keeps being broken, add it to `check.py`, prove it fails on the real past mistake, and do not write it here.

- Never commit with `--no-verify` or `SKIP=`. If a hook is wrong, fix the hook in the same commit and say why.
- A new kind of file gets its linter hook in the same change.
- When a hook fixes files in place, review the fixes, `git add` them, and commit again.

## Design rules check.py cannot see

- **Two entry points, two jobs.** `ship` works alone and ends with a PR. `hmt` talks and builds nothing until the user says so. A rule for one usually harms the other, so don't share lines between them.
- **Page, skill, or principle.** A gotcha for one kind of task is a line on the `ship` page. A skill is a capability that a second caller needs. A principle is a rule with a condition, not a procedure. A playbook (steps under `skills/ship/playbooks/`) needs eval evidence that the page alone loses: the last 14 were removed because they scored the same as the page at three times the cost.
- **Load through the harness.** Write "load the `<name>` skill" at the step that needs it. A path only resolves against the base directory of the skill just loaded, so never reach into a sibling skill. Only `ship` can locate a playbook.
- **Subagent briefs.** A subagent can't run slash commands. The same holds for a T3 Code delegate. Its brief names each skill to load, each principle to read through the `principles` skill, and the absolute path of any playbook. A worker inside a fan-out skill (`arena`, `architect`, `interrogate`, `team`) is told its role and not to fan out again.
- **T3 Code runs the agents.** Another vendor's model, a worker that writes, and a long run all go through `delegate_task`, never a headless CLI: a delegate is visible in the thread, wakes its parent, and can be sent a correction. How to do that is written once, in `t3-orchestrate`. A skill that delegates loads it and adds only what is its own.
- **Provider-agnostic prose.** T3 Code can run any of the three agents, so outside of T3 Code's own tools name capabilities ("spawn a subagent"), not one agent's tools. Put agent detection in scripts.
- **Bare names.** Route by `tdd`, not `yastack:tdd`, so the name works in all three agents.

## Changing the stack

Every change starts from evidence: a session where the stack did the wrong thing, did nothing, or made the user steer by hand. The commit message says what was asked, what the agent did, what it should have done, and which harnesses you tested it in with fresh sessions.

- Prefer editing an existing skill or playbook. A new file needs a second real use case.
- Keep only what the model would otherwise get wrong: exact steps, gotchas, commands, output shapes.
- Adopt from pstack with `/adopt-skill`. Keep the source text close to the original. Reject unmet dependencies instead of deleting the steps that need them.
- Text that can be a script, a check, or a test becomes one. Prose is the last resort.
- Removing is a feature. Propose deleting what no session routes to.
- Never bulk-import skill packs or generate batches of skills.

## Measuring whether text earns its place

`evals/hmt/` holds simulated conversations for `hmt` and a test of which messages load an entry point. Rerun `triggers.py` in all three harnesses when you change either entry point's name or description.

`evals/ablation/` runs the stack's text against a seeded code project in fresh isolated sessions. Read its `README.md` before you add or grow a skill, playbook, or principle on the strength of a belief that it helps.
