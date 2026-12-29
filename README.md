# yastack

Yes, yet another stack of AI skills. A personal skill stack for [T3 Code](https://github.com/pingdotgg/t3code) and the agents it runs: **Claude Code**, **Codex**, and **Antigravity (`agy`)**.

Skills that need a second model or a team of agents (`team`, `arena`, `interrogate`, `auto-goal`, and the review step in `ship`) use T3 Code's `delegate_task`. The rest also work in each agent on its own. Outside T3 Code, the delegating skills fall back to native subagents, without another vendor's model.

Two ideas taken from [pstack](https://github.com/cursor/plugins/tree/main/pstack):

- **Few entry points, one short page each.** Start with `ship` when you know what you want done (`/ship <task>` in Claude Code and Antigravity, `$ship <task>` in Codex). It holds the gotchas a strong model would otherwise miss (the main one: fix the whole class of a bug, not only the reported instance). Start with `hmt` ("help me think") when you don't know yet (`/hmt <idea>`, `$hmt <idea>`). It talks the idea through with you, and the result is a decision to build it, test it first, or drop it. The ablation eval (`evals/ablation/`) is why the pages are short: longer process scored the same at three times the cost.
- **Skills as tools, not steps.** The page names the other skills as tools for large or risky tasks, and never makes one mandatory. The agent and its subagents load each skill through their harness's skill loader. The two entry points load only when you or a brief name them, and naming them in the middle of a message works. Their descriptions carry that limit. Codex lists skills without descriptions, so both also set `policy.allow_implicit_invocation: false` in `agents/openai.yaml`. Only `ambition-audit` disables model invocation in every harness. `principles` is an index of short cross-cutting rules that the model may load for any task.

Everything else grows from real use, one observed failure at a time.

## Install

Install the plugin in every agent you use in T3 Code. Delegates load skills from their own agent's plugin.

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

Skills are namespaced as `yastack:<skill>`. A bare name still works when no other skill has it, so `/ship <task>` runs the entry point. The plugin omits `version`, so every commit on `main` is a new version.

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

Invoke the entry points with `$ship <task>` and `$hmt <idea>`.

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

- `skills/ship/`: the entry point for doing work, one page.
- `skills/hmt/`: the entry point for settling an idea first, one page.
- `skills/<name>/`: skills the entry points offer or the user invokes (shared across all three providers).
- `.claude-plugin/`: Claude Code plugin manifest and marketplace.
- `.antigravity-plugin/`: Antigravity CLI plugin manifest.
- `.codex-plugin/` and `.agents/plugins/marketplace.json`: Codex plugin manifest and marketplace.
- `scripts/check.py`: validates the stack's invariants and manifests.

`AGENTS.md` (imported by `CLAUDE.md`) has the design and the rules for changing the stack.

## Adopt from pstack

Use `/adopt-skill <pstack URL or path>` (or `$adopt-skill`) from this project. The project skill copies one item, replaces Cursor tools with T3 Code's and with provider-agnostic instructions, and rejects unmet required dependencies. It lives in `.agents/skills/adopt-skill/`.
