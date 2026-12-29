---
name: interrogate
description: "Adversaries try to break a change or design; only findings a run proves survive. Use for 'interrogate', 'adversarial review', 'challenge this', or 'tear this apart'."
---

# Interrogate

Adversaries try to break a change or a design. A finding survives only when a run proves it. Report the findings. Do not apply fixes.

## Frame

The scope is what the user names. Otherwise it is the branch diff from its merge base with the base branch, through the working tree. Load the `in-your-own-words` skill and state the intent with it, from the user's message, the commits, and the PR description. Ask the user when the intent is unclear.

## Fan out

Load the `t3-orchestrate` skill. Start three adversaries in one turn as worktree delegates with high reasoning effort, at least one on another vendor's model. When the scope has uncommitted work, hand it over as a snapshot commit, the way that skill describes.

Each brief holds the scope as exact SHAs, the intent, any principles that apply (tell the adversary to load the `principles` skill and read them), and this text:

> Break this change. Prove each finding with a run against the real code, such as a failing test, a repro script, or command output that shows the wrong behavior. For a design or plan, run a prototype or probe the current tree. Keep repros in your own worktree. Report each finding with a title, the exact command, the output it printed, and the output the intent requires. Leave out anything you did not run. That covers style, naming, structure, and risks that need a future change to matter. No findings is a valid result. You are one adversary: do this yourself, without starting other agents.

Do not tell an adversary what you suspect or what the others found.

## Verify

Rerun each finding's command yourself. Keep a finding when the output shows the failure and the failure breaks the intent. Drop the rest. Merge findings that share a root cause. Adversaries find different failures, so the verdict keeps every verified finding, not one adversary's list.

## Output

- **Intent**: the restatement.
- **Findings**: for each verified finding, the command, its output, how it breaks the intent, and the adversaries that found it, by model. Say "no verified findings" when none survive.
- **Dropped**: for each adversary, the count of dropped findings and why.
