---
name: zoom-out
description: "Treat a pile of problems in one area as one: name its class, compare with standard practice, propose a target. Use for 'zoom out', 'big picture', or before narrow fixes."
---

# Zoom out

The user points at symptoms. Your subject is the area that produces them. Treat the current structure as evidence, not as a constraint. A narrow fix that keeps a bad structure in place is a cost, not progress.

Let the task determine what to present and how. For research or brainstorming, you can stop with evidence and ideas. Use steps 6 and 7 when the task calls for a recommendation and a plan. As a subtask, feed the findings into the larger task without a separate report.

Load the `principles` skill before step 2. Read each named principle at its step.

## Steps

1. **Collect the symptoms.** List every problem the user raised in this conversation. Then survey the area yourself (the CI config, the ops scripts, the docs tree, the module) and add the problems the user did not mention. Give each one its evidence: a file, a command output, or a quote.
2. **Find the shared cause.** Name the one property of the area that produces most of the symptoms, such as "every repo hand-writes its deploy steps in shell" or "docs are grouped by when they were written, not by what the reader needs". Map each symptom to it. List the narrow fixes already made in this area, from the conversation and from `git log`. Fixes that left the overall picture unchanged all assumed the premise "the structure is fine". Treat them as failed fixes per the `attack-the-premise` principle. If the symptoms share no cause, treat them separately and stop here.
3. **Name the problem class.** Give 2-3 candidate names the field uses for this kind of problem, such as "pipeline sprawl", "configuration drift", or "docs without an information architecture". For each candidate, predict one symptom it implies that is not on your list, and look for it in the area. Keep the class whose prediction you found. Track which predictions failed.
4. **Find how mature teams solve it.** Search the web for the standard approaches to the class. Look at the official docs of the tools involved, standards and books, engineering blogs, and well-known open-source projects that do it well. Find 2-3 distinct approaches, not one. Cite the sources you rely on. Label anything you know only from memory as unverified. Never invent a paper, a post, or a company's practice.
5. **Separate constraints from history.** For each reason the area can't simply adopt a standard approach, classify it. Hard means a real requirement you can name: a compliance rule, a platform you can't leave, a budget, a hardware limit. History means it was built that way, a past choice, or a convention nobody tested. When the area is under git, load the `why` skill to find why each obstacle exists before you classify it. Only hard constraints shape the target.
6. **Give a verdict.** Pick one: keep the structure and fix the instances, reshape the structure, or replace it with a standard approach. Narrow fixes that failed in step 2 count against "keep". If the existing structure or the user's own idea is the problem, say no and show the standard approach that replaces it.
7. **Describe the target and the path.** Describe the target as what you would build from scratch for this area, knowing what you know now, per the `redesign-from-first-principles` principle. Keep it the smallest target that removes the shared cause. List the steps from here to the target, each one shippable on its own. Put removals first, per the `subtract-before-you-add` principle. Mark each narrow fix from step 1 as a step on the path, made obsolete by the target, or worth doing now anyway because it is cheap or urgent.

## Filing issues

When the discussion ends in issues, load the `technical-writing` skill before writing issue bodies. File the target first as one issue with the verdict, the problem class, the sources, and the path. Each narrow issue links to it and names the step of the path it belongs to. Do not file an issue for a fix the target makes obsolete. A narrow issue that leaves the shared cause in place says so in its body.
