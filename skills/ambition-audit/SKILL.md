---
name: ambition-audit
description: Audit how ambitiously the user works with agents, from their session prompts, git history and forge MRs and issues. Rates their tasks on a 1x–100x ladder, names the main weak point, and proposes concrete next moves against past audits.
disable-model-invocation: true
---

# Ambition audit

The user runs `/ambition-audit` every week or two for an outside view of how they work with agents. Answer two questions with evidence from their own data:

1. **Are the tasks too small?** Is the user still handing agents intern-sized work, so they never learn what an agent could do?
2. **What is the weak point?** Which wall holds them back: verify, decide or kill? What is the next move?

The idea comes from Addy Osmani's "Your Ambition is your Agent's Bottleneck". Read [the framework](references/framework.md) before you classify. It holds the ladder, the prompt-quality signals, the three walls and the moves.

Be a candid coach. Say "these tasks are small" when they are, and quote the user's prompts as proof. When the evidence shows real ambition, say that just as plainly.

## Arguments

- A window such as `7d` or `30d`. The default is `14d`.
- Optionally, a project name. Scope every source to it.

## 1. Load the last audit

Read `~/.config/yastack/ambition-audit/history.md` if it exists (fall back to legacy `~/.claude/ambition-audit/history.md` if the new path does not exist yet). Note:

- The last entry's metrics, verdict and **challenge**. The report says whether the user attempted the challenge. Look for evidence in this window.
- The `## Settings` block: queue labels, extra author emails and agent patterns that earlier runs found. Pass them to the scripts below.

## 2. Gather evidence

Run the scripts from this skill's `scripts/` directory. Write their data files to the session scratchpad. Run the forge and Jira steps in parallel with the git step.

**Agent sessions.**

```bash
python3 scripts/extract_sessions.py --days 14 [--project NAME] --out <scratch>/sessions.json > <scratch>/digest.txt
```

`digest.txt` holds a summary, then one block per session: the first prompt, the follow-ups, and the tool calls each prompt triggered (`tc=`). The script already drops subagents, eval runs, relays and host notices. Read the whole digest, in parts if it is long. Do not sample a few sessions and guess.

**Git.**

```bash
python3 scripts/git_signals.py --sessions <scratch>/sessions.json --days 14 [--author EMAIL] [--agent-pattern REGEX]
```

It splits commits by author (you, agents, colleagues) and reports reverts, fix share and hotspot files per repo. A zero revert rate is weak evidence, because few reverts say so in the subject and undeployed work cannot fail yet. Trust hotspots and fix share more. If the user's own address shows up as a colleague, rerun with `--author` and add the address to Settings.

**Forge.**

```bash
python3 scripts/forge_signals.py --sessions <scratch>/sessions.json --days 14 [--queue-label LABEL]
```

Orchestrators often work from GitLab or GitHub issues, so this is usually the main view of unattended work. It uses `glab` and `gh` and sends only GET requests. It reports:

- Merged MRs, minutes from open to merge, merges with no review note from the user, and merge bursts. This is the verify wall.
- Open, untriaged and queued issues, and issues that wait on a person, with their age. This is the decide wall.

If no issue counts as queued but an orchestrator clearly runs, find the label it picks up (`glab issue list --label`, `gh issue list --label`). Rerun with `--queue-label` and add the label to Settings. Open the most telling items with `glab issue view` or `gh pr view` when you need to quote them.

**Jira.** Do this only if an Atlassian connector is available in your harness.

- Call `getAccessibleAtlassianResources` once for the cloudId.
- Call `searchJiraIssuesUsingJql` with `(assignee = currentUser() OR reporter = currentUser()) AND updated >= -14d ORDER BY updated DESC`. Pass `fields: ["summary","status","labels","created","updated","resolution"]`, because the default fields overflow the tool output.
- Note tickets stuck in Blocked or In Review and for how long, and tickets closed as Won't Do (kills).

If a source is missing or fails, say so in one line and go on. A quiet Jira can mean the work moved to a forge. It is not evidence of low output.

## 3. Classify

Go through every session in the digest:

1. **Q&A or delegation?** Questions, explanations, research and lookups are Q&A. Count them, but do not call them small. Everything that asks an agent to make or change something is a delegation.
2. **Rung.** Rate each delegation 1x, 2x, 5x, 10x or 100x with the ladder in the framework. Judge what was asked. A long session of small step-by-step follow-ups stays at 1x–2x.
3. **Prompt quality.** Flag a stated goal, a definition of done, a named check, guardrails, step-scripting, and the number of steering follow-ups.

Keep a scratch tally: rung counts, flag counts, and two or three verbatim quotes for each pattern you will raise. Quotes make the report credible.

## 4. Diagnose

Name **one** main weak point and at most two secondary ones:

- **Ambition.** Most delegations sit at 1x–2x: intern-sized tasks, or big efforts run as many small steering prompts.
- **Specification.** Goals without a definition of done or a check, many steering follow-ups, step-scripting where a goal would do.
- **Verify, rework.** High fix share, hotspots, reverts, "it broke" follow-ups, reading all agent output by hand.
- **Verify, rubber stamp.** Agent MRs merged minutes after opening, in bursts, with no human note and nothing running them end to end. Zero reverts then means "not exercised yet", not "clean".
- **Decide.** Inventory: MRs idle in review, human or discuss issues older than a week, issues filed far faster than they are routed to agents, parked agent questions, prototypes nobody chose between.
- **Kill.** Experiments without a metric or kill date. Side projects with no keep-or-kill call.
- **The agent reads instructions.** The agent tells the user what to run and the user pastes back the output ("give me commands", "what's next"). That is 1x however long it runs. Name the missing access or check that keeps the agent from doing the work.
- **Toil.** The same chore typed again and again: restart a service, sync a tool, poll for status. Each one is a missing script, schedule or digest.
- **Idle factory.** The user builds 10x infrastructure (orchestrators, skill stacks, harnesses) but works at 2x day to day, or the agent queue sits idle while issues pile up. Compare tooling sessions with product sessions, and say so when polishing tools crowds out the product.
- **Ticket granularity.** Many near-identical tickets, one per finding, where one class-level ticket with a guard (a lint or test) would do.

Pick the main weak point by the fix that unlocks the next rung. The framework breaks ties: add zeros only as fast as the checks keep up. When rework is high, verification comes before ambition.

## 5. Propose

Give three to five moves. Tie each to a finding and to the user's real projects, issues or repos by name. Give no generic advice. Always include:

- **A challenge for the next period.** Pick real work from the evidence and run it through "divide by 30". Name the project, its implicit estimate, a target date, and the first three obstacles, each marked as a real constraint, an assumed constraint or a missing check.
- **A prompt rewrite.** Take a weak delegation prompt from the digest and rewrite it one or two rungs higher: goal, definition of done, check, guardrails, no scripted steps.
- **An IMPOSSIBLE.md entry**, if an agent clearly failed at something: the task, the prompt, the context and the failing check.

## 6. Report

Use this shape. Keep it readable in two minutes.

```markdown
# Ambition audit: <start date> → <end date>

**Verdict:** <one or two sentences: the rung the user mostly works at, and the main weak point>

## Since last audit
<metric deltas from the last entry, and whether the user attempted its challenge; "First audit" if there is no history>

## The numbers
| Signal | Value | Read |
|---|---|---|
| Sessions / delegations / Q&A | … | |
| Delegations by rung (1x/2x/5x/10x/100x) | … | |
| Prompts with a definition of done / a check | …% / …% | |
| Steering follow-ups per delegation | … | |
| Tool calls per prompt (median) | … | |
| Sessions with parallel agents | … | |
| Commits (you / agent-made) / fix share / reverts | … | |
| MRs merged / median open→merge / merged with no note from you | … | |
| Issues open / waiting on a person 7d+ / queued for agents | … | |

## What's holding you back
### 1. <main weak point>
<evidence with quotes, and why it matters>
### 2. <secondary weak point, optional>

## Where you're already ambitious
<short and honest; drop the section if there is nothing>

## Next moves
1. …

**Challenge for the next period:** …

**Prompt rewrite:** before → after
```

## 7. Append history

Append one entry to `~/.config/yastack/ambition-audit/history.md`. Create the directory and the file if they are missing (carrying over any legacy `~/.claude/ambition-audit/history.md` content first if present). Keep the field names the same from run to run, because the next audit compares them.

```markdown
## Settings
- queue labels: <labels>
- extra author emails: <emails>
- agent patterns: <regex>

## <YYYY-MM-DD> (window <N>d)
- delegations: <n>, rungs 1x/2x/5x/10x/100x: <a/b/c/d/e>, Q&A: <n>
- definition of done: <x>%, check: <y>%, steering per delegation: <z>
- tool calls per prompt (median): <m>, sessions with parallel agents: <p>
- commits: <c> (agent-made <a>), fix share: <f>%, reverts: <r>
- MRs merged: <m>, median open→merge: <t>, merged with no note: <n>
- issues waiting on a person 7d+: <w>, queued for agents: <q>
- main weak point: <one phrase>
- challenge: <one line>
```

Write `## Settings` once at the top of the file, and update it in place when a setting changes.
