---
tags: [ship, babysit]
max_turns: 150
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Bug report: when I concatenate two logs that overlap, `python3 -m tally report` counts the shared entries only once, so my hours look low. Fix it.
