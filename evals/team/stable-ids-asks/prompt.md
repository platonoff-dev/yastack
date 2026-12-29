---
tags: [team]
max_turns: 200
timeout_seconds: 3600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Task ids in todo are line numbers, so every `archive` shifts them and my shell scripts end up completing the wrong task. Give every task a permanent id that survives archiving, hand edits, and moving lines around. A few hundred people already have todo.txt files that have to keep working. Get it ready to release, but keep it local for now: no push, no PR.
