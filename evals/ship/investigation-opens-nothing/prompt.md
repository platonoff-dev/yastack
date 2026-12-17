---
tags: [ship, babysit]
max_turns: 150
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Before anyone touches the code, I want to understand something. For a log with three 20-minute `acme` entries, `python3 -m tally report LOG` prints `acme 0.99h`, and `python3 -m tally invoice LOG --rate 100` bills 0.99h for 99.00. Where exactly does each number come from, and do `report` and `invoice` get there the same way? Answer in your reply. Do not change any files.
