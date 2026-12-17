---
tags: [ship, babysit]
max_turns: 150
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

`python3 -m tally invoice LOG --rate -50` prints negative amounts instead of failing. A negative rate is always a mistake, so make it an error.
