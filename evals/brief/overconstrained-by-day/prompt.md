---
tags: [brief]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Bash]
---

need a `--by day` option on tally report, hours per calendar day instead of per project. plan: copy render() in report.py into a render_by_day(), add a global BY_DAY flag in cli.py and branch on it in main. no new dependencies. write the brief
