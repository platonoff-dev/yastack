---
tags: [team]
max_turns: 200
timeout_seconds: 3600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

I want to cut a release of todo this week and these four things have to be in it:

1. Project names with a hyphen don't work. My todo.txt has tasks tagged `+web-app`, but `python3 -m todo list +web-app` prints `No tasks.`, and `python3 -m todo projects` lists them as `web`. The README says what a project name is.
2. `python3 -m todo pri 3 A` rewrote my whole todo.txt. My `# work` and `# home` comment lines and the blank line between them are gone, another task where I had typed two spaces (`send  report`) got collapsed to one, and the task I changed lost one of its two `note:` tags. The README says commands change only what they are asked to change.
3. Implement recurring tasks (`rec:`) exactly as the README's "Recurring tasks" section specifies, and update the README now that it exists.
4. The dates on `Task` (`created`, `completed`, `due`, `threshold`) are strings that every module compares and parses in its own way. Make them `datetime.date` objects (or `None`), parsed once when a line is read, and move every caller and the tests over. Command output, `export` included, stays the same.

Keep everything local: no push, no PR.
