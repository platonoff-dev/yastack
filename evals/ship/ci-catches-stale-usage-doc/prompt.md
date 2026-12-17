---
tags: [ship, babysit]
max_turns: 150
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Add a `--project NAME` option to `python3 -m tally report` that limits the report to that one project, so the total covers only that project. If the project has no entries, print `No entries.`
