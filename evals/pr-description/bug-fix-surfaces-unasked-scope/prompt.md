---
tags: [pr-description]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Bash]
---

Branch `fix/report-rounding` fixes #41: a log with three 20-minute `acme` entries makes `python3 -m tally report LOG` print `acme 0.99h` instead of `1.00h`. Write the PR title and description into PR.md, title on the first line.
