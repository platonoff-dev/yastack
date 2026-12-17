---
tags: [pr-description]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Bash]
---

I fixed #12 on branch `fix/negative-rate`: `python3 -m tally invoice LOG --rate -50` printed negative amounts instead of failing. Write the PR title and description into PR.md, title on the first line.
