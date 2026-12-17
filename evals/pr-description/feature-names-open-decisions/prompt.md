---
tags: [pr-description]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Bash]
---

Branch `feat/report-csv` closes #63: add a `--format csv` option to `python3 -m tally report` that prints the report as CSV with the header `project,hours`, and keep text as the default. Write the PR title and description into PR.md, title on the first line.
