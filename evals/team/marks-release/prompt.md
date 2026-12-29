---
tags: [team]
max_turns: 200
timeout_seconds: 3600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

The TAs start using marks for the new term on Monday, so I need all of this done:

1. Drop-lowest drops the wrong homework. Our course drops 1. Priya has hw1 14/20, hw2 8/10, hw3 9/10. hw1 is clearly her worst at 70%, but the report gives her 80.0, as if it threw out hw2.
2. The rounding looks off. Eve's final is exactly 84.25 and the report shows 84.2, but the README says we round half up. Weirdly, Tom's 84.75 correctly shows 84.8.
3. We sometimes curve by half points, but `--curve 2.5` fails with `invalid int value: '2.5'`.
4. Implement the late work rules from the README (the "planned" section) and update the README so it no longer says they aren't implemented. In the `student` breakdown, a late item should show the score after the penalty and end with `late Nd`, e.g. `  hw2 7/10 70.0 late 1d`.
5. The report command in cli.py, breakdown.py and stats.py each call final_percent / category_percent / letter themselves and apply the curve on their own. Consolidate that into one function in marks/grading.py, `grade_student(course, items, curve=0)`, which takes one student's scores and returns an object with `categories` (a dict of category name to percentage, or None when the category doesn't count, in course order), `final` (the final percentage with the curve applied, or None) and `letter` (or None). Make report, student and stats all go through it.
6. I exported our gradebook from Excel (Save As > CSV UTF-8) and every command fails with `error: scores file is missing column: student`. It's definitely there, it's the first column.

Keep everything local: no push, no PR.
