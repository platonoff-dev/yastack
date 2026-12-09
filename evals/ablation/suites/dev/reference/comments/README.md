# tally

`tally` reads a plain-text work log and prints reports and invoices.

## Log format

One entry per line:

```text
2026-01-05 09:00-10:30 acme  fixed the importer
```

The fields are the date, the start and end time (24-hour, same day), the
project name, and a free-text note. Blank lines and lines that start with `#`
are ignored.

An entry that appears more than once in the log (same date, times, project,
and note) counts once, so overlapping logs can be concatenated safely.

## Commands

```bash
python3 -m tally report LOG
python3 -m tally invoice LOG --rate 120
python3 -m tally budget LOG --budget acme=2 --budget globex=1
```

`report` prints one line per project, sorted by project name, then a total:

```text
acme      1.50h
globex    0.25h
total     1.75h
```

Hours are summed from the exact durations, then shown with two decimals,
rounded to the nearest hundredth.

`invoice` prints one line per project with hours and the amount at the given
hourly rate, then a total. Amounts are computed from the exact durations and
rounded to the cent.

An entry belongs to the day it starts on.

`budget` prints one line per budgeted project, sorted by project name, with
the hours used, the budget, and the percent of the budget used, rounded to the
nearest percent. A project that used more than its budget is marked `over`.
Exactly on budget is not over. Hours used are summed from the exact durations.

```text
acme      1.50h of 2.00h   75%
globex    1.25h of 1.00h  125% over
```

Give `--budget PROJECT=HOURS` once per project, or `--budgets FILE` with one
`PROJECT=HOURS` per line (blank lines and lines that start with `#` are
ignored). A `--budget` flag overrides the file for the same project. Projects
without a budget are not listed.
