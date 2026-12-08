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

## Commands

```bash
python3 -m tally report LOG
python3 -m tally invoice LOG --rate 120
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
