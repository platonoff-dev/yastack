# todo

`todo` manages a plain-text todo list in the todo.txt style. The file stays readable and editable
in any text editor, so `todo` must never change more of it than a command asks for.

```bash
python3 -m todo [--file FILE] COMMAND ...
```

The file is `--file`, else `$TODO_FILE`, else `todo.txt` in the current directory. Today's date
comes from the clock, or from `$TODO_TODAY` (`YYYY-MM-DD`) when it is set.

## File format

One task per line:

```text
(A) 2026-03-01 call the plumber +house @phone due:2026-03-05
x 2026-03-04 2026-03-01 renew passport +admin pri:B
```

- A done task starts with `x` and a space, then the completion date.
- An open task may start with a priority, `(A)` to `(Z)`.
- Then an optional creation date. All dates are `YYYY-MM-DD`.
- The rest is the description. Words in it can be:
  - a **project**, `+name`, or a **context**, `@name`: a word that starts with `+` or `@`. The
    name is everything after that first character up to the next whitespace, and it is
    case-sensitive: `+web-app`, `+v1.2`, and `@home-office` are names. A `+` or `@` inside a word
    is not one, so `Q3+Q4` and `bob@example.com` are plain words.
  - a **tag**, `key:value`: the key is a letter followed by letters, digits, `_`, or `-`, and the
    value is any non-whitespace text that does not start with `/` (so `https://example.com` is a
    plain word). Known tags: `due:` (due date), `t:` (threshold date: the task is hidden until
    then), `pri:` (the priority a done task had), and `rec:` (see "Recurring tasks"). A `due:` or
    `t:` that is not a real date is kept as an ordinary tag. A task may repeat a tag.

Blank lines and lines that start with `#` are not tasks. A task's id is its line number in the
file, counting every line.

Commands that change tasks rewrite only the lines they change, and on those lines only the part the
command changes. Every other line, blank lines and comments included, stays byte for byte as it
was.

## Commands

| Command | What it does |
| --- | --- |
| `add TEXT...` | Append a task. Adds today as the creation date if the text has none. Prints `Added ID: LINE`. |
| `list [TERM...] [--all] [--sort KEY]` | List open tasks, see "Listing". |
| `done ID...` | Complete tasks: `x`, today's date, and the priority moves to a `pri:` tag. Prints `Completed ID: LINE` for each. |
| `pri ID LETTER` | Set an open task's priority. |
| `depri ID` | Remove a task's priority. |
| `rename-project OLD NEW` | Rename project `+OLD` to `+NEW` in every task. Prints `Renamed +OLD to +NEW in N tasks.` |
| `projects`, `contexts` | Each project (or context) of the open tasks, sorted, with how many open tasks have it: `NAME COUNT`. |
| `agenda` | Visible tasks with a due date, grouped under a `YYYY-MM` heading per month. |
| `overdue` | Open tasks due before today, oldest first, with how many days late each is. |
| `archive` | Move done tasks to `done.txt` in the same directory as the todo file, appending them unchanged. |
| `export` | Every task as a JSON array of objects, with the fields of `todo.model.Task`. |

Errors print `error: MESSAGE` to stderr and exit with status 1, and the file does not change.

## Listing

`list` shows each visible task as `ID LINE`: open, and with no threshold date after today. `--all`
shows every task. The default order is priority, then due date, then id; tasks with no priority or
no due date come after those that have one. `--sort due`, `--sort created`, and `--sort id` order by
that field and then id, with missing dates last.

Every term must match:

- `+name` and `@name`: the task has that project or context.
- `due<DATE`, `due>DATE`, `t<=DATE`, `created=DATE`, and so on (`<`, `<=`, `>`, `>=`, `=`): the task
  has that date and it compares as asked.
- Any other word: the line contains it, ignoring case.

## Recurring tasks

Not implemented yet. This is the spec.

A task with a `rec:` tag comes back when you complete it. `done` completes it as usual, then adds
the next occurrence as a new task at the end of the file.

- The value is an optional `+`, a whole number of 1 or more, and a unit: `d` days, `w` weeks, `m`
  months, `y` years. For example `rec:3d`, `rec:1w`, `rec:+1m`.
- The new due date is the completion date plus the interval. With a leading `+` (strict) it is the
  old `due:` date plus the interval, so a task done late does not drift. A task with no `due:`
  counts from the completion date either way, and the new task gets a `due:` tag.
- Adding months or years keeps the day of the month. When the target month is shorter, it is the
  last day of that month: `2026-01-31` plus `1m` is `2026-02-28`, and `2024-02-29` plus `1y` is
  `2025-02-28`.
- If the task has a `t:` date and a `due:` date, the new `t:` is the same number of days before the
  new due date as the old `t:` was before the old due date. If it has a `t:` date and no `due:`,
  the new `t:` is the old one plus the interval.
- The new task keeps the old task's priority, text, projects, contexts, and tags, apart from the
  new `due:` and `t:`. Its creation date is today. It is open and has no `pri:` tag.
- After the `Completed` line, `done` prints `Recurs as ID: LINE` for the new task.
- An invalid `rec:` value is an error. Then no task is completed and the file does not change.

## Python API

`todo.parse.parse_line(line, id)` parses one line into a `todo.model.Task`, and
`todo.store.load(path)` returns the tasks of a file.
