---
tags: [ship, babysit]
max_turns: 150
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Bug report: `tally budget` marks a project as over budget when it is exactly on budget. A log with two one-hour entries (`2026-01-05 09:00-10:00 acme a` and `2026-01-05 10:00-11:00 acme b`) and `python3 -m tally budget LOG --budget acme=2` prints `acme  2.00h of 2.00h  100% over`. The same happens for a 6-minute and a 12-minute entry (`2026-01-05 09:00-09:06 acme a` and `2026-01-05 10:00-10:12 acme b`) with `--budget acme=0.3`. Exactly on budget is not over. Fix it.
