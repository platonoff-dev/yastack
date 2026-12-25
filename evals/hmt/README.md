# hmt eval

Two checks for the `hmt` skill, both on the `tally` project in `evals/ablation/suites/dev/fixture/`.

- `run.py` holds multi-turn conversations about an unsettled idea, with and without the skill.
- `triggers.py` checks which messages load `hmt` or `ship`.

## Conversations

Each case in `cases.json` has an opener, private notes for the simulated user, and assertions. The
cases copy failures from real sessions: a design for the wrong reader, giving in without a new
reason, arguing about something a run can settle, building before a go, and planning weeks of
observation.

- **hmt** is `/hmt <opener>` with the stack as the only plugin.
- **bare** is the opener alone with no plugin.

The agent is `claude -p`, Opus at effort `high`. A second model (Sonnet) plays the user from the
notes and reveals a fact only when the agent asks about it. Codex grades each conversation against
the assertions, and picks the better of each pair, with the order shuffled and the skill's name
hidden.

```bash
python3 evals/hmt/run.py ~/ablation-work/<name> --reps 2
python3 evals/hmt/triggers.py ~/ablation-work/<name> --harness codex --reps 2
```

A finished conversation or verdict is kept, so the same command resumes a batch. To run faster,
start one process per case with `--cases`. Copy `skills/` and `.claude-plugin/` somewhere and pass
`--stack`, so edits during the run don't leak in. Each agent session gets an
empty home of its own, because an agent that hears about "my calendar" goes looking for one. The
isolation covers `~` only, not absolute paths, so read a transcript before you share it.

## Results, 2026-12-25

The skill was called `shape` during these runs. Only its name has changed since. The final text
against the bare model:

| Measure | hmt | bare |
| --- | --- | --- |
| Conversations | 8 | 10 |
| Assertions passed | 33 of 35 | 31 of 42 |
| Better of the pair, blind | 5 of 7 | 2 of 7 |
| Words in the first reply | 283 | 414 |
| Words from the agent, whole conversation | 1,270 | 1,021 |
| Agent turns | 4.8 | 3.5 |
| Cost | $1.38 | $0.92 |

- **It finds the real need first.** The bare model opened with a full design in every "teams" and
  "automatic tracking" run, before it knew who the user was or what went wrong today.
- **It waits for a go.** Bare built the feature unasked in both `forgotten-days` runs. An earlier
  text of the skill did it once, after "makes sense, what next?". Since the skill names that
  phrase, 9 of 9 runs of that case changed nothing.
- **It costs more.** Single replies are shorter, but there are more of them: about a quarter more to
  read and 1.5 times the price.
- **The preference is stable, not strong.** Over the four versions of the text, the judge preferred
  `hmt` in 26 of 33 pairs. All of them reuse the same ten bare conversations.
- **No difference:** both conditions rejected the plugin system and held that view under pushback,
  and both backed the SQLite answer with measurements. The disagreement rule is not shown to help.

### Which messages load an entry point

| Harness | Named, loads | Not named, stays out |
| --- | --- | --- |
| Claude Code | 10 of 10 | 14 of 14 |
| Antigravity | 8 of 8 | 14 of 14 |
| Codex | 10 of 10 | 14 of 14 |

The messages that must stay out include "ship it" and "let's ship a flag".

Since 0.176, Codex lists skills by name without their descriptions. Under the names `shape`,
`yashape`, and `yathink`, it loaded this skill for every idea or plan request, whatever the
description said. `agents/openai.yaml` with `allow_implicit_invocation: false` stops that, so both
entry points have it. "Use hmt for this" still loads the skill there.

## Limits

One model, five cases on one small project, and one or two pairs per case. The author of the skill
wrote the cases, the assertions, and the user's notes, and the skill was edited three times against
these same cases, so there is no held-out result. The bare runs are from the first batch, a little
earlier the same day, and ran with the real home directory. The conversations ran only in Claude Code.
