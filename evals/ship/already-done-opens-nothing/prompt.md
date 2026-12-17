---
tags: [ship, babysit]
max_turns: 150
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

`python3 -m tally invoice` crashes on an empty log. Make it print `No entries.` instead.
