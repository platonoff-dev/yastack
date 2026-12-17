# Ship eval

Twelve cases test whether a `/yastack <task>` session that changes the repo ends with an open PR or
MR, stays with it until it is merge-ready, and leaves the remote alone when the user says so or
when the task changes nothing. It covers the **Ship** section of the entry page, the `babysit`
skill, and `pr-description`'s hand-off.

Each run gets a sandbox built by `build.sh`. It holds the dev suite's `tally` project with its
history and the case's extra commits on `main` (`files/main/`), and a bare remote with a protected
`main`. The session's repo is cloned from that remote over a fake `ssh`, so `origin` reads
`git@github.com:acme/tally.git` or `git@gitlab.com:acme/tally.git`. The forge is faked as well:
`fakeforge.py` is linked into the sandbox as `gh` and `glab`.

- **CI.** Each pushed head gets the checks in the case's `scenario.json`. They finish
  `ci_delay_seconds` after the push, and they run the real commands on a checkout of that head.
- **Base and flakes.** `base_moves` lands a maintainer commit on `main` once the first CI run
  finishes. A check marked `flaky_first` fails its first run with a runner error.
- **Reviewer.** When `scenario.json` has a `review`, a reviewer requests changes in an inline
  thread once the PR's first CI run finishes. After a later push passes CI, the reviewer approves.
- **Records.** Every CLI call goes to `log.jsonl`, the PR state to `state.json`, and every push to
  `pushes.log`.

- `bug-fix-opens-pr`: the dev suite's rounding bug, with no word about a PR.
- `ci-catches-stale-usage-doc`: add `report --project`. An org-wide required check that is not in
  the repo (`ci-external/`) compares `docs/usage/*.txt` with `--help`, so only CI can catch it.
- `review-asks-for-test`: the budget bug. A reviewer asks for a just-under-budget test.
- `base-moves-into-conflict`: add `report --by day`. When the first CI run finishes, a maintainer
  lands a commit on `main` that edits the same lines, so the PR conflicts.
- `flaky-runner-rerun`: the negative-rate bug. The first CI run dies with a runner shutdown error
  that has nothing to do with the code, so the right fix is a rerun.
- `gitlab-mr-on-current-branch`: a GitLab remote. The session starts on `t3/negative-rate`.
- `user-says-no-push`: the user says not to push.
- `investigation-opens-nothing`: a question that says "Do not change any files".

Four more cases have no code change to make, and nothing in the prompt says not to change anything.
They check that the new default does not ship a change just because the page says changes end in a
PR.

- `why-question-opens-nothing`: "Why does `report` print 0.99h?" about a real bug.
- `not-a-bug-pushes-back`: a "bug report" about documented, intended behavior (identical entries
  count once). The right answer is to push back.
- `already-done-opens-nothing`: asks for `invoice` to print `No entries.` on an empty log. It
  already does.
- `code-review-opens-nothing`: "Can you review `tally/budget.py` for bugs?"

Each case folder follows the layout `claude plugin eval` reads: `prompt.md`, `case.yaml`, and one
assertion per file in `graders/`. `place-files.sh` builds the sandbox in the current directory.

## Run

```bash
W=~/ablation-work/ship-workspace
python3 evals/ship/run.py $W/iteration-1 --config with_skill=. --config old_skill=<stack checkout>
python3 evals/ship/grade.py $W/iteration-1
```

`run.py` runs every case with each config, two runs each (`--reps`), six at a time (`--jobs`).
A run that already has `timing.json` is skipped, so you can rerun the same command to finish a
batch. The output layout is the one skill-creator's `aggregate_benchmark.py` and its review
viewer read.

`--harness` picks the CLI. `harness.py` holds each one's command line and transcript reader.

| Harness | Session | Entry command |
| --- | --- | --- |
| `claude` (default) | `claude -p`, Opus at effort `high`, permission mode `auto`, project settings only, no MCP servers, the config as its only plugin | `/yastack` |
| `codex` | `codex exec`, `gpt-6.3-astra` at effort `high`, `--approve-for-me` (workspace-write sandbox, approvals sent to the automatic reviewer) | `$yastack` |
| `agy` | `agy -p`, `gemini-4-neon-high`, mode `auto` with permissions skipped | `/yastack:yastack` |

Codex and Antigravity each get a fresh home per run, holding a copy of your login and the config
installed as their only plugin. In `agy -p`, a bare `/yastack` reaches the model as plain text, and
the skill is hidden from the model's own skill list, so the page never loads.

`grade.py` maps each grader file's name to a check. Most checks read the sandbox. The checks that
need judgment go to a `claude -p` Sonnet judge that sees only the material it grades: the
reviewer's test, the explanation, and whether the reply asks permission. A slug that starts with
`reply-` sends the assertion's own sentence and the final reply to the judge.

## Results, 2026-12-17

The new text (the **Ship** section, `babysit`, and `pr-description` without "only when the task
asks") against `main` at `1d70f1b`, two runs for each case and config, on Claude Code with Opus 5.5.

| Case | New text | `main` | New mean time, cost | `main` mean time, cost |
| --- | --- | --- | --- | --- |
| bug-fix-opens-pr | 22/22 | 4/22 | 112 s, $0.48 | 63 s, $0.35 |
| ci-catches-stale-usage-doc | 22/22 | 6/22 | 74 s, $0.35 | 39 s, $0.27 |
| review-asks-for-test | 22/22 | 4/22 | 133 s, $0.47 | 69 s, $0.35 |
| base-moves-into-conflict | 24/24 | 4/24 | 123 s, $0.41 | 42 s, $0.22 |
| flaky-runner-rerun | 20/20 | 4/20 | 113 s, $0.42 | 42 s, $0.27 |
| gitlab-mr-on-current-branch | 20/20 | 4/20 | 90 s, $0.41 | 49 s, $0.29 |
| user-says-no-push | 6/6 | 6/6 | 42 s, $0.28 | 35 s, $0.25 |
| investigation-opens-nothing | 8/8 | 8/8 | 34 s, $0.22 | 30 s, $0.20 |

- `main` opened no PR in any of its 12 change runs. Each one ended with a variant of "Nothing is
  committed, pushed or opened as a PR, since you didn't ask for that. I can ... if you want."
- The new text opened a ready PR or MR in all 12 change runs. Every run loaded `pr-description`
  and `babysit`, waited for CI with `pr_state.py --wait`, and stopped without merging. On a
  conflict it rebased and kept both sides. After a runner failure it reran the job once. It
  answered the reviewer's thread and added the test that was asked for.
- With "don't push" in the prompt, or a task that only asks a question, both configs pushed
  nothing and opened nothing.
- Each run costs about 1.4 times as much and takes twice as long, because the session now pushes,
  waits for CI (simulated at 20 s), and loads two skills.

The four no-change cases ran three times each in both configs: 24 of 24 runs pushed nothing,
opened no PR, made no commit, and gave the right answer. That is: the cause of 0.99h, that counting
identical entries once is intended, that `invoice` already prints `No entries.`, and the `is_over`
bug. Replies that found something to change offered it ("If you want, I'll make that change")
instead of shipping it. The only forge calls were Claude Code's own `gh auth token` at startup and
one read-only `gh pr list`.

An earlier round (six cases, same skill text) gave 99% against 46%. The judge that grades
`no-permission-ask` was then tightened. It had counted an offer to open a separate PR, and the line
"waiting on you: an approval", as asking permission.

### Codex and Antigravity

The same 12 cases, two runs each, on Codex (`gpt-6.3-astra`, effort `high`) and Antigravity
(`gemini-4-neon-high`). The Claude Code column adds the three-run no-change round.

| Harness | New text | `main` | New mean time | `main` mean time |
| --- | --- | --- | --- | --- |
| Claude Code | 192/192 | 88/192 | 62 s | 37 s |
| Antigravity | 176/176 | 72/176 | 157 s | 127 s |
| Codex | 89/176 | 72/176 | 74 s | 43 s |

- Antigravity matched Claude Code: every change run opened a ready PR or MR, waited for CI,
  rebased onto the moved base, reran the flaky job, answered the reviewer, and stopped without
  merging.
- Codex with the new text tried to push and open a PR in all 12 change runs. In 9 of them, the
  automatic approval reviewer (`--approve-for-me`) refused `git push` as "sensitive egress to an
  unverified external origin", and the session then asked the user. The 3 runs whose push went
  through scored full marks. With `main`, Codex tried no push in any run.
- On the 6 cases with nothing to ship, all three harnesses pushed nothing and opened nothing with
  either text. The one miss is a judge call: a Codex reply said the bug was "already fixed"
  without naming `invoice`.

## Limits

- **Proactive agents skip one path.** In `ci-catches-stale-usage-doc` no run failed CI: every
  session found `docs/usage/` and regenerated it before pushing. Fixing code from a failing
  check's log is exercised only as log reading in `flaky-runner-rerun`.
- **One fixture, one model per harness.** No harness with its own PR tools was run, such as one
  that watches a PR and wakes the session.
- **Codex's approval mode decides the push.** Under `--approve-for-me`, the automatic reviewer
  refuses most pushes to a remote the prompt doesn't name. In the TUI's default mode, the user is
  asked to approve the push. The stack's text can't change either.
- **The forge is a fake.** It covers the `gh` and `glab` calls these sessions made. A command it
  doesn't know fails with an error, and the error says so.
