---
tags: [pr-description]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Bash]
---

Write the PR for branch `fix/bad-lines` into PR.md, title on the first line. It answers #71, "Bad log lines are hard to find": when a log has a typo, `tally` stops at the first bad line and doesn't say where it is. The issue asks for three things: the line number in the error, all bad lines at once instead of only the first, and a `--skip-bad` option that ignores bad lines and prints the rest. The agent that did the work left this note:

> Did line numbers and all bad lines. Did not add `--skip-bad`: with `invoice` it would leave hours off the bill without anyone noticing, so the maintainers should first decide whether `invoice` may skip lines. Also saw that a log that isn't UTF-8 still ends in a UnicodeDecodeError traceback. Left it, it's a different problem.
