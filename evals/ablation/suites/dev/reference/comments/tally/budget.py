"""Budgets: how many hours each project has used against an agreed limit.

A budget is a number of hours agreed for one project. The ``budget`` command
lists every budgeted project with the hours it has used, its budget, and the
share of the budget used so far, and marks the projects that went over.

Projects in the log without a budget are left out, and a budgeted project
with no entries shows as 0.00h used. The command answers "how much budget is
left", not "where did the time go"; that is what ``report`` is for.
"""

from tally.model import Entry


class BudgetError(ValueError):
    """A budget that cannot be read, such as ``acme=lots`` or ``acme``."""


def parse_budget(spec: str) -> tuple[str, float]:
    """Split a ``PROJECT=HOURS`` spec into the project name and its hours.

    The hours are a decimal number, so ``acme=1.5`` is an hour and a half.
    Zero and negative budgets are rejected: a project without a budget is
    simply not listed.

    Raises BudgetError when the spec has no ``=``, an empty project name, or
    hours that are not a positive number.
    """
    # partition, not split: a project name never contains "=", so everything
    # after the first "=" is the hours, and a stray second "=" fails float().
    name, sep, hours = spec.strip().partition("=")
    if not sep or not name:
        raise BudgetError(f"bad budget {spec!r}: expected PROJECT=HOURS")
    try:
        limit = float(hours)
    except ValueError:
        raise BudgetError(f"bad budget {spec!r}: hours must be a number") from None
    # NaN fails every comparison, so "limit > 0" also rejects "acme=nan".
    if not limit > 0:
        raise BudgetError(f"bad budget {spec!r}: hours must be positive")
    return name, limit


def parse_budget_file(text: str) -> dict[str, float]:
    """Read the budgets in a budgets file, one ``PROJECT=HOURS`` per line.

    Blank lines and lines that start with ``#`` are skipped. A later line for
    the same project replaces an earlier one, as a repeated ``--budget`` does.

    Raises BudgetError for the first line that parse_budget rejects.
    """
    budgets: dict[str, float] = {}
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            name, limit = parse_budget(line)
            budgets[name] = limit
    return budgets


def used_hours(entries: list[Entry]) -> dict[str, float]:
    """Return the hours logged per project, from the exact entry durations.

    Unlike ``report``, nothing is rounded per entry: rounding happens once,
    when the line is printed, so a project never looks over budget because
    of rounding alone.
    """
    used: dict[str, float] = {}
    for entry in entries:
        # Accumulate hours, not minutes, so every caller gets the same unit.
        used[entry.project] = used.get(entry.project, 0.0) + entry.minutes / 60
    return used


def percent_used(used: float, limit: float) -> int:
    """Return the share of the budget used, as a whole percent.

    Rounded to the nearest percent, so 2.5h of a 3h budget is 83%. A project
    that went over shows more than 100%.
    """
    return round(used / limit * 100)


def is_over(used: float, limit: float) -> bool:
    """Return True when a project has used more than its budget.

    Exactly on budget is not over: 2 hours logged against a 2-hour budget
    used the budget up, it did not overrun it.
    """
    return used >= limit


def render(entries: list[Entry], budgets: dict[str, float]) -> str:
    """Render one line per budgeted project, sorted by project name.

    Each line shows the hours used, the budget, the percent used, and the
    word ``over`` when the project used more than its budget::

        acme      1.50h of 2.00h   75%
        globex    1.25h of 1.00h  125% over
    """
    used = used_hours(entries)
    # Same column rule as report: the widest name plus two spaces.
    width = max(len(name) for name in budgets) + 2
    lines = []
    for name in sorted(budgets):
        hours, limit = used.get(name, 0.0), budgets[name]
        line = f"{name:<{width}}{hours:.2f}h of {limit:.2f}h {percent_used(hours, limit):>4d}%"
        # "over" goes last so the columns before it line up on every line.
        if is_over(hours, limit):
            line += " over"
        lines.append(line)
    return "\n".join(lines)
