---
tags: [pr-description]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Bash]
---

Write the PR for branch `perf/parse-dedupe` into PR.md, title on the first line. It fixes #57: `tally report` takes about a minute on a log with tens of thousands of lines. The agent that did the work left this note:

> Replaced the O(n^2) duplicate check in parse_log with a set. `python3 -m unittest discover -s tests -q`: 13 tests OK. report on a generated 40,000-line log: 39 s before, 0.4 s after, same output.
