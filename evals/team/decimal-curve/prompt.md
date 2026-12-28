---
tags: [team]
max_turns: 200
timeout_seconds: 3600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

We sometimes curve by half points, but `python3 -m marks report course.json scores.csv --curve 2.5` fails with `argument --curve: invalid int value: '2.5'`. Can you make that work? Keep it local: no push, no PR.
