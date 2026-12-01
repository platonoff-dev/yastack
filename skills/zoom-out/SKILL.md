---
name: zoom-out
description: "Treat a pile of problems in one area (code, CI, ops, docs, process) as one problem: name its class, compare the area with standard industry practice, give a verdict on the current structure, and propose a target before narrow fixes. Use for 'zoom out', 'big picture', 'how do others solve this', 'what is the standard way', when one area keeps producing small problems, or before filing issues from a discussion of several problems."
---

# Zoom out

The user points at symptoms. Your subject is the area that produces them. Treat the current structure as evidence, not as a constraint. A narrow fix that keeps a bad structure in place is a cost, not progress.

Load the `principles` skill with `Skill` before step 2. Steps 2, 6, and 7 name principles from it. Read each named principle at its step.

## Steps

1. **Collect the symptoms.** List every problem the user raised in this conversation. Then survey the area yourself (the CI config, the ops scripts, the docs tree, the module) and add the problems the user did not mention. Give each one its evidence: a file, a command output, or a quote.
2. **Find the shared cause.** Name the one property of the area that produces most of the symptoms, such as "every repo hand-writes its deploy steps in shell" or "docs are grouped by when they were written, not by what the reader needs". Map each symptom to it. List the narrow fixes already made in this area, from the conversation and from `git log`. Fixes that left the overall picture unchanged all assumed the premise "the structure is fine". Treat them as failed fixes per the `attack-the-premise` principle. If the symptoms share no cause, say so, fix them one by one, and stop here.
3. **Name the problem class.** Give 2-3 candidate names the field uses for this kind of problem, such as "pipeline sprawl", "configuration drift", or "docs without an information architecture". For each candidate, predict one symptom it implies that is not on your list, and look for it in the area. Keep the class whose prediction you found. Say which predictions failed.
4. **Find how mature teams solve it.** Search with `WebSearch` for the standard approaches to the class. Look at the official docs of the tools involved, standards and books, engineering blogs, and well-known open-source projects that do it well. Find 2-3 distinct approaches, not one. Cite each source you read. Label anything you know only from memory as unverified. Never invent a paper, a post, or a company's practice.
5. **Separate constraints from history.** For each reason the area can't simply adopt a standard approach, classify it. Hard means a real requirement you can name: a compliance rule, a platform you can't leave, a budget, a hardware limit. History means it was built that way, a past choice, or a convention nobody tested. When the area is under git, load the `why` skill with `Skill` to find why each obstacle exists before you classify it. Only hard constraints shape the target.
6. **Give a verdict.** Pick one: keep the structure and fix the instances, reshape the structure, or replace it with a standard approach. Put the verdict in the first line of the output. Narrow fixes that failed in step 2 count against "keep". If the existing structure or the user's own idea is the problem, say no and show the standard approach that replaces it.
7. **Describe the target and the path.** Describe the target as what you would build from scratch for this area, knowing what you know now, per the `redesign-from-first-principles` principle. Keep it the smallest target that removes the shared cause, per the `laziness-protocol` principle. List the steps from here to the target, each one shippable on its own. Put removals first, per the `subtract-before-you-add` principle. Mark each narrow fix from step 1 as a step on the path, made obsolete by the target, or worth doing now anyway because it is cheap or urgent.

## Filing issues

When the discussion ends in issues, file the target first as one issue with the verdict, the problem class, the sources, and the path. Each narrow issue links to it and names the step of the path it belongs to. Do not file an issue for a fix the target makes obsolete. A narrow issue that leaves the shared cause in place says so in its body.

## Output

Load the `technical-writing` skill with `Skill` before you write the output or an issue body, and write both through it.

Keep the output to one screen, except the symptoms table.

```markdown
**Verdict:** <keep and fix instances | reshape | replace with X>. <One sentence why.>

## Problem class
<Name>. <One sentence on what defines it.> Checked by: <the prediction you confirmed>.

## Symptoms
| Symptom | Evidence | From the shared cause? |

## How others solve it
| Approach | Who does it this way | Fits here? | Source |

## Constraints vs history
| Reason it looks hard | Hard or history | Why |

## Target and path
<Target in 2-4 lines.>
1. <Shippable step.>

## Narrow fixes
| Fix | On the path, obsolete, or do now |
```
