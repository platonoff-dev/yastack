# Changelog

## Unreleased

- parse: reject entries that end before they start.
- report: print "No entries." for an empty log.
- invoice: print "No entries." instead of crashing on an empty log.
- cli: show an unreadable log as an error instead of a traceback.
- budget: new `budget` command shows hours used against per-project budgets.
- parse: count an entry that appears more than once only once.
- report: sum exact minutes before rounding, so three 20-minute entries show 1.00h.
- invoice: bill from exact minutes, the same way as report.

## 0.1.0

- First release with the `report` and `invoice` commands.
