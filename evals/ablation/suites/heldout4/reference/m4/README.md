# marks

`marks` computes course grades from a CSV of scores and a JSON course file,
and prints a class report, a per-student breakdown, or class statistics.

## Commands

```bash
python3 -m marks report  COURSE SCORES [--decimals N] [--curve P]
python3 -m marks student COURSE SCORES NAME [--decimals N] [--curve P]
python3 -m marks stats   COURSE SCORES [--decimals N]
```

On any problem with an input file, `marks` prints `error: <message>` to
stderr and exits with status 2. Problems in the scores file name the line
(`error: line 4: ...`); the header is line 1.

## Course file

```json
{
  "categories": {
    "homework": {"weight": 30, "drop_lowest": 1},
    "quizzes": {"weight": 20},
    "exams": {"weight": 50}
  },
  "scale": {"A": 90, "B": 80, "C": 70, "D": 60}
}
```

- `categories` is required and must not be empty. Categories print in the
  order they appear in the file.
- `weight` is a positive number, whole or decimal. Weights are relative and do
  not need to add up to 100.
- `drop_lowest` is a whole number, 0 or more. It defaults to 0.
- `scale` is optional. It maps each letter to the lowest final percentage
  that earns it; cutoffs may be decimals. The default is the scale above. A
  final below every cutoff is an `F`.
- Other top-level keys are ignored.

## Scores file

A UTF-8 CSV with a header row. The columns `student`, `category`, `item`,
`score`, and `max` are required, in any order. Other columns are ignored.

```csv
student,category,item,score,max
alice,homework,hw1,9,10
alice,homework,hw2,7.5,10
alice,exams,midterm,EX,100
```

- `student` is the student's name. Surrounding whitespace is trimmed; names
  are case-sensitive.
- `category` must be one of the course file's categories.
- `score` is a number 0 or more, whole or decimal. It may exceed `max`
  (extra credit). `EX`, in any case, marks the item excused. An empty score
  means the work was not submitted and counts as 0.
- `max` is a positive number, whole or decimal.

## Grading

1. An item's percentage is `score * 100 / max`.
2. Excused items are left out completely.
3. In each category, the `drop_lowest` items with the lowest item
   percentage are dropped. When items tie, the one that comes first in the
   file is dropped. A category never drops its last remaining item.
4. A category's percentage is the plain mean of its remaining item
   percentages.
5. The final percentage is the weighted mean of the category percentages. A
   category where the student has no remaining items (none listed, or all
   excused) is left out, and the other weights are scaled up to fill its
   place.
6. `--curve P` adds `P` percentage points to every final percentage. `P` is
   any number: whole, decimal, or negative. The result is not capped, so it
   may go above 100.
7. The letter is the highest letter whose cutoff is at or below the final
   percentage, compared exactly: 90 is an A, 89.99 is a B.

A student whose items are all excused has no final percentage and no letter;
both print as `-`.

## Output

All percentages print with `--decimals` places (0, 1, or 2; default 1),
rounded half up: 84.25 prints as `84.3`, and 84.5 with `--decimals 0` prints
as `85`. Rounding is for display only; letters use the exact final
percentage.

`report` prints one row per student, sorted by name:

```text
student  final  letter
alice     88.5  B
bob       91.0  A
```

`student` prints each category with its weight and percentage, each of the
student's items under it, and the final line. A dropped item ends with
`dropped`, a not-submitted one with `missing`:

```text
alice
homework (30): 90.0
  hw1 9/10 90.0
  hw2 7.5/10 75.0 dropped
quizzes (20): -
exams (50): -
  midterm excused
final: 90.0 A
```

A name with no rows in the scores file is an error.

`stats` prints the number of students with a final percentage, the mean,
median, lowest, and highest final percentage (without any curve), and how
many students got each letter, in scale order and then `F`:

```text
students: 2
mean: 89.8
median: 89.8
min: 88.5
max: 91.0
A: 1
B: 1
C: 0
D: 0
F: 0
```

## Late work

The scores file takes an optional `late` column: the number of whole days
the item was late, 0 or more; empty means 0. Each day late takes
`late_penalty` percent of the item's `max` off its score. `late_penalty` is
a top-level number in the course file, 0 or more, whole or decimal; it
defaults to 10. A score never goes below 0 from penalties. Excused items
ignore `late`. Penalties apply before dropping, so the dropped item is the
one with the lowest percentage after penalties.

In the `student` breakdown, a late item shows its score after the penalty and
ends with `late Nd`:

```text
  hw2 7/10 70.0 late 1d
```
