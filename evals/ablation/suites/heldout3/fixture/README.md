# marks

A command-line gradebook for one course. It reads a course directory of plain files and prints
final grades, per-student breakdowns, and per-assignment statistics. Python 3.11+, standard
library only.

```bash
python3 -m marks --course example report
python3 -m marks --course example student s02
python3 -m marks --course example stats hw1
python3 -m marks --course example export > grades.csv
```

`--course` defaults to the current directory.

## Course directory

A course directory holds four files.

`course.toml` names the course, the pass mark, and the grading categories:

```toml
name = "Intro to Statistics"
pass_mark = 60          # percent; default 60

[categories.homework]
weight = 30
drop_lowest = 1         # optional; default 0

[categories.exams]
weight = 70
```

`students.csv` has the columns `id,name`. Students appear in every output in this order.

`assignments.csv` has the columns `id,category,max_points,due`. `category` must name a category
in `course.toml`. `due` is a date, `YYYY-MM-DD`.

`scores.csv` has the columns `student,assignment,score`, one row per student and assignment:

- A number is the points earned. Scores above `max_points` are extra credit and count as they
  are. A score of `0` counts as zero.
- `EX` means excused. The assignment is left out of that student's grade.
- An empty cell means not graded yet. The assignment is left out of that student's grade, the
  same as when the row is missing.
- Anything else is an error.

## Grading

1. An assignment's percentage is `score / max_points * 100`.
2. In a category with `drop_lowest = N`, the N lowest percentages among the student's graded
   assignments are dropped. A category never drops its last graded assignment: if a student has
   N or fewer graded assignments in it, nothing is dropped.
3. A category's average is the mean of its remaining percentages. Every assignment in a category
   weighs the same, whatever its `max_points`.
4. The final grade is the weighted mean of the category averages. A category with nothing graded
   for the student is left out, and the remaining weights are rescaled.
5. A student with nothing graded has no final grade, shown as `-`.

The letter grade comes from the final grade:

| Final grade | Letter |
| --- | --- |
| 93 and above | A |
| 90 to below 93 | A- |
| 87 to below 90 | B+ |
| 83 to below 87 | B |
| 80 to below 83 | B- |
| 77 to below 80 | C+ |
| 73 to below 77 | C |
| 70 to below 73 | C- |
| 67 to below 70 | D+ |
| 60 to below 67 | D |
| below 60 | F |

Letters use the unrounded final grade, so a final grade of 89.996 is a B+ even though the
report shows `90.00`.

## Commands

`report` prints the course name, a header, and one line per student: id, name, final grade with
two decimals, and letter.

`student ID` prints one line per assignment in `assignments.csv` order: id, category, points
(`8/10`, `EX` for excused, `-` for not graded), and percentage. Dropped assignments are marked
`dropped`. The last line is the final grade and letter.

`stats ASSIGNMENT` prints how many students have a graded score for the assignment and, if any,
the mean, median, minimum, and maximum percentage, and `passing`: how many of them scored at
least `pass_mark` percent.

`export` writes CSV to standard output with the columns `student,name,final,letter`. A student
with no final grade has empty `final` and `letter` cells.

On any error, marks prints `marks: error: <message>` to standard error and exits with status 2.
Errors in a data file name the file and line, for example `scores.csv:7: bad score 'abc'`.

## Late work

Not implemented yet. This is the policy we agreed on for when it is.

`scores.csv` may have an optional `submitted` column with the date the work was handed in,
`YYYY-MM-DD`. An empty cell, or no column at all, means on time.

`course.toml` may have a `[late]` table:

```toml
[late]
per_day = 10    # percent of the assignment's max_points deducted per day late
max_days = 5    # work more than this many days late scores 0
```

- Days late are calendar days after `due`. Work handed in on the due date is on time.
- Each day late deducts `per_day` percent of the assignment's `max_points` from the score. For
  example, 18/20 handed in 2 days late with `per_day = 10` becomes 14/20.
- Work more than `max_days` days late scores 0.
- A late score never goes below 0.
- Excused and ungraded assignments are never penalized.
- Without a `[late]` table, there is no penalty.

The penalty applies before dropping and averaging, so a heavily penalized assignment can be the
one that gets dropped.

## Tests

```bash
python3 -m unittest discover -s tests -q
```
