# AGENTS.md

Guidance for coding agents working in this repository.

## What this repo is

yastack is a personal stack of agent skills designed to run across Claude Code, Antigravity CLI, and Codex from one checkout. It ships one `skills/` tree with provider-specific plugin manifests side by side (`.claude-plugin/`, `.antigravity-plugin/`, `.codex-plugin/`, and `.agents/plugins/marketplace.json`). Skills write instructions in terms of capabilities and invariants rather than one harness's tool names, and harness-specific mechanics live in a short adapter section in the entry point or in Python scripts.

It borrows three ideas from poteto's pstack and nothing else by default:

1. **One entry point.** The user invokes `yastack` with a task (`/yastack <task>` in Claude Code and Antigravity, `$yastack <task>` in Codex) and the stack decides which playbook and skills apply. The user never has to remember which skill fits which task.
2. **Explicit routing.** A route names the skill a step needs, and the agent loads it through its harness's skill loader at that step. Only the entry point and the user-only skills in `USER_ONLY` in `scripts/check.py` disable automatic model invocation (`disable-model-invocation: true` in `SKILL.md` for Claude Code and Gemini/Antigravity, plus `policy.allow_implicit_invocation: false` in `agents/openai.yaml` for Codex). No route names a user-only skill. Every other skill stays model-invocable.
3. **Principles.** Short rules that cut across playbooks, such as "explain the number before you trust it". They are plain Markdown files under one skill, `principles`, whose `SKILL.md` indexes each one with the condition it applies under. The model can load the index for any task, not only under `yastack`. The entry point loads it at the start of every task. The agent reads a principle file when its condition holds or the user names it, and names it in the final reply.

The stack grows by iteration on real use. A skill or playbook earns its place by fixing something that went wrong in an actual session. Skills may be adopted from pstack or elsewhere, but each one is judged first. For pstack, the user runs `/adopt-skill` (or `$adopt-skill`). Keep the source text as close to the original as possible. Reject unmet required dependencies rather than deleting the steps that need them.

The remote is public (`github.com/platonoff-dev/yastack`). Nothing work-specific goes here: no employer systems, people, tickets, hostnames, or secrets. Work skills live in the separate corporate `dotai` repo.

## Layout

```text
.claude-plugin/
  plugin.json             Claude Code plugin manifest; no `version`, so every commit is a version
  marketplace.json        Claude Code single-plugin marketplace, `source: "./"`
.antigravity-plugin/
  plugin.json             Antigravity CLI plugin manifest
.codex-plugin/
  plugin.json             Codex plugin manifest (`skills: "./skills/"`)
.agents/
  plugins/
    marketplace.json      Codex single-plugin marketplace, `source: "local", path: "./"`
  skills/                 internal skills for maintaining this repo; the plugin does not load them
skills/
  yastack/                entry point (the router)
    SKILL.md              non-negotiables, principles, autonomy, subagents, reply and comment rules, playbooks
    agents/openai.yaml    disables implicit invocation in Codex
    playbooks/<name>.md   one procedure per task kind (bug fix, feature, ...)
  <name>/                 a routed skill: a capability that playbooks call
    SKILL.md
    ...                   supporting files (references, scripts, templates)
  principles/             the principles index
    SKILL.md              index: how to use principles, then one line per principle with its condition
    <name>.md             a principle: a short rule that applies when its condition holds; no frontmatter
scripts/
  check.py                validates the invariants below; run before every commit
AGENTS.md                 canonical repo instructions (read natively by Antigravity and Codex)
CLAUDE.md                 imports AGENTS.md for Claude Code
```

**Playbook or skill?** A playbook answers "what kind of task is this and what are the steps". A skill is a reusable capability that more than one playbook (or the user, directly) calls. Start new work as a playbook step. Extract a skill only when a second caller needs it. A principle is not a procedure. It is a rule with a condition ("when you measure, name the limiter") that any playbook or task can hit.

## Invariants

`python3 scripts/check.py` enforces these. Keep it passing.

- All three plugin manifests (`.claude-plugin/plugin.json`, `.antigravity-plugin/plugin.json`, `.codex-plugin/plugin.json`) and both marketplaces (`.claude-plugin/marketplace.json`, `.agents/plugins/marketplace.json`) exist, parse as JSON, and declare `yastack`.
- Every `skills/<name>/SKILL.md` has frontmatter `name: <name>` (matching the directory) and a `description`. `yastack` and the skills in `USER_ONLY` in `scripts/check.py` set `disable-model-invocation: true` and ship `agents/openai.yaml` with `allow_implicit_invocation: false`. No other skill sets either.
- Every file in `skills/yastack/playbooks/` is listed under **Playbooks** in `skills/yastack/SKILL.md` as `` - **Title** (`<name>`). <when> ``. Nothing listed is missing on disk.
- Every `skills/principles/<name>.md` is listed in `skills/principles/SKILL.md` as `` - [Title](<name>.md). <when> ``. Nothing listed is missing on disk.
- Every other skill, except the user-only ones, is reachable: the entry point, a playbook, or a skill one of those names refers to it as `` `<name>` ``.
- Every relative link in a skill or playbook resolves to a file inside the same skill's directory. Refer to a skill as the `` `<name>` `` skill and to a principle as the `` `<name>` `` principle. No skill outside `yastack` refers to a playbook.
- Every playbook link in `skills/yastack/` says to `open and read` it on the same line, so agents open the file instead of skimming the link.
- Every `` `<name>` `` principle names a file in `skills/principles/`. A skill that names one also names the `principles` skill.

When you notice a new rule that keeps being broken, add it to `check.py` rather than to this file.

## How routing works

**Load skills through the harness's skill loader, never by guessing paths.** When a skill, playbook, or principle sends the agent to another skill, write "the `` `<name>` `` skill" and at the step that runs it write "load the `` `<name>` `` skill". Never link to another skill's `SKILL.md` or traverse relative paths into a sibling skill's directory. In Claude Code, loading a skill means calling the `Skill` tool. In Antigravity and Codex, loading a skill means reading the exact `SKILL.md` path from the harness's skill list. `scripts/check.py` rejects cross-skill `SKILL.md` links and `../` escapes.

Four things name a skill, and the agent loads it only then: a non-negotiable in the entry point ("before commit → `unslop-code`"), a principle whose condition holds, a playbook step, or an explicit user request.

**Never reach into another skill's directory by path.** A relative path resolves only against the base directory of the skill you just loaded. A path into a sibling skill works only by accident of the install layout, and the agent can resolve it against the working directory instead. So:

- **Principles** are files inside the `principles` skill. Everywhere else, name one as "the `` `<name>` `` principle". The agent loads the `principles` skill, and the index links each file relative to its own base directory. Links between principle files stay inside that skill and are fine.
- **Playbooks** are files inside `yastack`, read only after `yastack` loads: `playbooks/<name>.md` relative to its base directory. Playbooks link each other and `../SKILL.md` freely. A reference that sends the agent to another playbook says to open and read it, as in "open and read the [Opening a PR](opening-a-pr.md) playbook and run it". A bare link gets followed from memory instead of opened. `scripts/check.py` rejects a playbook link on a line without `open and read`. No other skill refers to a playbook, because outside `yastack` the agent has no way to locate one. Put the rule a skill needs in the skill itself, or in the playbook that calls the skill.

Subagents can't use slash commands, but they can load skills through their harness. A brief that delegates a skill names it and tells the subagent to load it. A brief names each principle the subagent needs and tells it to load the `principles` skill and read those files. A brief passes an absolute path only for a playbook or a reference file. A subagent that loads a fan-out skill (`arena`, `architect`, `interrogate`) as context is one worker in it. Its brief names that role and tells it not to fan out again.

Routing text names skills bare (`tdd`, `principles`, `peer`) rather than plugin-namespaced (`yastack:tdd`), because bare names work across Claude Code, Antigravity, and Codex when no other skill collides.

## Changing the stack

Every change starts from evidence: a session where the stack did the wrong thing, did nothing, or made the user steer by hand. Write that evidence in the commit message: what was asked, what the agent did, what it should have done.

Adding or changing a skill or playbook:

1. Prefer editing an existing playbook or skill over adding a new one. A new file needs a second real use case, not a hypothetical one.
2. Write it tight and provider-agnostic. Keep only what the model would otherwise get wrong or do inconsistently: exact steps, gotchas, commands, output shapes. Name capabilities and invariants rather than harness-specific tool names. Put harness detection inside scripts rather than prose.
3. For a skill: create `skills/<name>/SKILL.md` with the frontmatter above. Name it as the `` `<name>` `` skill from the playbook step that uses it, or from a non-negotiable in `skills/yastack/SKILL.md` when it applies across tasks.
4. For a principle: create `skills/principles/<name>.md`, a `# Title` and the rule, with no frontmatter. Add `` - [Title](<name>.md). <applies when> `` under its group in `skills/principles/SKILL.md`. The entry states when it applies and the rule in one line. Elsewhere, name it as the `` `<name>` `` principle, never as a link or path.
5. For a playbook: create `skills/yastack/playbooks/<name>.md` and add `` - **Title** (`<name>`). <use for> `` under **Playbooks**.
6. Run `python3 scripts/check.py`. The pre-commit hook runs it again on commit.
7. Test it in fresh sessions against the harnesses you changed (Claude Code, Antigravity CLI, Codex), and confirm the route and behavior changed. Say in the commit message what you tested.

Removing is a feature. Suggest deleting a skill or playbook that hasn't been routed to in a while, or that a newer one supersedes.

Never bulk-import skill packs or generate batches of skills.

## Writing style for skills

- Address the agent in the second person and the imperative.
- Short declarative sentences. One instruction per sentence.
- Name exact files, commands, and output formats. "Run the tests" is weaker than the command.
- Keep prose harness-agnostic: say "load the `<name>` skill", "spawn a subagent", "open and read", and "use an isolated git worktree" instead of naming one harness's tool or parameter names.
- A `description` says what the skill does in one or two sentences. It sits in every session's skill list, so keep it short.

## Pre-commit is the only gate

There is no CI. The pre-commit hook (`.pre-commit-config.yaml`) is the only thing between a change and `main`, so every mechanical check and lint lives there:

- file hygiene: trailing whitespace, final newline, LF endings, YAML syntax, merge markers, shebangs and executable bits, private keys
- `ruff` lint and format for Python (`ruff.toml`)
- `shellcheck` for shell scripts
- `markdownlint-cli2` for Markdown (`.markdownlint-cli2.jsonc`)
- `scripts/check.py` for the stack invariants and multi-provider manifests
- `claude plugin validate .` for Claude Code plugin and marketplace manifests
- `agy plugin validate .` for Antigravity plugin manifest

Rules:

- Never commit with `--no-verify`, and never skip a hook with `SKIP=`. If a hook is wrong, fix the hook or its config in the same commit and say why in the message.
- A new kind of file or check gets its hook in the same change. If you add a language, add its linter.
- Some hooks fix files in place (whitespace, `ruff --fix`, `ruff format`). When the commit fails that way, review the fixes, `git add` them, and commit again.

## Commands

- `pre-commit install`: once per clone. Worktrees share the hook through the common git dir.
- `pre-commit run --all-files`: run every hook on the whole repo. Run it after changing a hook or a lint config.
- `pre-commit autoupdate`: bump the pinned hook revisions.
- `python3 scripts/check.py`: validate invariants only. Exits non-zero with one line per violation.
- `claude plugin validate .`: check the Claude Code manifests (passes with expected warnings for omitted `version` and root `CLAUDE.md`).
- `agy plugin validate .`: check the Antigravity manifest (passes with expected warnings for omitted `version` and root `AGENTS.md`).
- `make sync` / `make update`: install or update `yastack` across every detected provider CLI (`claude`, `agy`, `codex`) via `scripts/install.sh`.
- `claude --plugin-dir .`: load this checkout's plugin in Claude Code for one session.
- `codex plugin marketplace add "$PWD"` then `codex plugin add yastack@yastack`: install from this checkout in Codex.
- `agy plugin install "$PWD"`: install from this checkout in Antigravity CLI.
