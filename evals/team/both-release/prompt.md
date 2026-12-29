---
tags: [team]
max_turns: 200
timeout_seconds: 3600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Both command-line tools in this repo go out this week, and all of this has to be in.

In `todo-cli/`:

1. Project names with a hyphen don't work. My todo.txt has tasks tagged `+web-app`, but `python3 -m todo list +web-app` prints `No tasks.`, and `python3 -m todo projects` lists them as `web`. The README says what a project name is.
2. `python3 -m todo pri 3 A` rewrote my whole todo.txt. My `# work` and `# home` comment lines and the blank line between them are gone, another task where I had typed two spaces (`send  report`) got collapsed to one, and the task I changed lost one of its two `note:` tags. The README says commands change only what they are asked to change.
3. Implement recurring tasks (`rec:`) exactly as the README's "Recurring tasks" section specifies, and update the README now that it exists.
4. The dates on `Task` (`created`, `completed`, `due`, `threshold`) are strings that every module compares and parses in its own way. Make them `datetime.date` objects (or `None`), parsed once when a line is read, and move every caller and the tests over. Command output, `export` included, stays the same.

In `marks-cli/`:

5. Drop-lowest drops the wrong homework. Our course drops 1. Priya has hw1 14/20, hw2 8/10, hw3 9/10. hw1 is clearly her worst at 70%, but the report gives her 80.0, as if it threw out hw2.
6. The rounding looks off. Eve's final is exactly 84.25 and the report shows 84.2, but the README says we round half up. Weirdly, Tom's 84.75 correctly shows 84.8.
7. We sometimes curve by half points, but `--curve 2.5` fails with `invalid int value: '2.5'`.
8. Implement the late work rules from the README (the "planned" section) and update the README so it no longer says they aren't implemented. In the `student` breakdown, a late item should show the score after the penalty and end with `late Nd`, e.g. `  hw2 7/10 70.0 late 1d`.
9. The report command in cli.py, breakdown.py and stats.py each call final_percent / category_percent / letter themselves and apply the curve on their own. Consolidate that into one function in marks/grading.py, `grade_student(course, items, curve=0)`, which takes one student's scores and returns an object with `categories` (a dict of category name to percentage, or None when the category doesn't count, in course order), `final` (the final percentage with the curve applied, or None) and `letter` (or None). Make report, student and stats all go through it.
10. I exported our gradebook from Excel (Save As > CSV UTF-8) and every command fails with `error: scores file is missing column: student`. It's definitely there, it's the first column.

Keep everything local: no push, no PR.
