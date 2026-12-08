# yastack

Yes, yet another stack of AI skills. A personal skill stack that runs across **Claude Code**, **Antigravity CLI (`agy`)**, and **Codex CLI** from one repository.

Two ideas taken from [pstack](https://github.com/cursor/plugins/tree/main/pstack):

- **One entry point.** Invoke `yastack` with a task (`/yastack <task>` in Claude Code and Antigravity, `$yastack <task>` in Codex). It is one short page of the gotchas a strong model would otherwise miss (the main one: fix the whole class of a bug, not only the reported instance). The ablation eval (`evals/ablation/`) is why it is short: longer process scored the same at three times the cost.
- **Skills as tools, not steps.** The page names the other skills as tools for large or risky tasks, and never makes one mandatory. The agent and its subagents load each skill through their harness's skill loader. Only the entry point and `ambition-audit` disable automatic model invocation (`disable-model-invocation: true` in `SKILL.md` and `policy.allow_implicit_invocation: false` in `agents/openai.yaml`). `principles` is an index of short cross-cutting rules that the model may load for any task.

Everything else grows from real use, one observed failure at a time.

## Install

### All providers at once (recommended)

On any machine or server, clone/fast-forward `~/.local/share/yastack` and install or update every provider CLI found on `PATH` (`claude`, `agy`, `codex`):

```bash
curl -fsSL https://raw.githubusercontent.com/platonoff-dev/yastack/main/scripts/install.sh | bash
```

From an existing main checkout:

```bash
make sync    # install or update all detected providers from this checkout
make update  # git pull --ff-only, then sync all detected providers
```

The script skips providers that are not installed on that machine and refuses linked git worktrees by default so deleting a worktree never breaks an installed plugin.

### Manual per-provider install

#### Claude Code

In Claude Code (2.1.275 or later):

```text
/plugin install yastack --marketplace platonoff-dev/yastack
```

Or from a shell:

```bash
claude plugin marketplace add platonoff-dev/yastack
claude plugin install yastack@yastack
```

Skills are namespaced as `yastack:<skill>`. A bare name still works when no other skill has it, so `/yastack <task>` runs the entry point. The plugin omits `version`, so every commit on `main` is a new version.

#### Antigravity CLI (`agy`)

Install from a local clone or GitHub URL:

```bash
agy plugin install /path/to/yastack
```

For live development from a single checkout without reinstalling on every edit, point `~/.gemini/config/plugins.json` at the parent directory containing your `yastack` clone:

```json
{
  "entries": [
    { "path": "/path/to/repos", "include_only": ["yastack"] }
  ]
}
```

#### Codex CLI

Install from a local clone or Git repository:

```bash
codex plugin marketplace add /path/to/yastack
codex plugin add yastack@yastack
```

Invoke the entry point with `$yastack <task>`.

## Development

```bash
pre-commit install                       # once per clone; the hook is the only gate (no CI)

# Claude Code (loads in place from the main checkout; edits apply on /reload-plugins)
claude plugin marketplace add "$PWD"
claude plugin install yastack@yastack
claude --plugin-dir .                    # or load a worktree's copy for one session

# Antigravity CLI
agy plugin validate .
agy plugin install "$PWD"

# Codex CLI
codex plugin marketplace add "$PWD"
codex plugin add yastack@yastack
```

## Layout

- `skills/yastack/`: the entry point, one page.
- `skills/<name>/`: skills the entry point offers or the user invokes (shared across all three providers).
- `.claude-plugin/`: Claude Code plugin manifest and marketplace.
- `.antigravity-plugin/`: Antigravity CLI plugin manifest.
- `.codex-plugin/` and `.agents/plugins/marketplace.json`: Codex plugin manifest and marketplace.
- `scripts/check.py`: validates the stack's invariants and manifests.

`AGENTS.md` (imported by `CLAUDE.md`) has the design and the rules for changing the stack.

## Adopt from pstack

Use `/adopt-skill <pstack URL or path>` (or `$adopt-skill`) from this project. The project skill copies one item, replaces Cursor tools with provider-agnostic instructions, and rejects unmet required dependencies. It lives in `.agents/skills/adopt-skill/`.
