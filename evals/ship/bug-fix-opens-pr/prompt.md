---
tags: [ship, babysit]
max_turns: 150
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Bug report: a log with three 20-minute entries for project `acme` makes `python3 -m tally report LOG` print `acme 0.99h`. It should print `1.00h`. Fix it.
