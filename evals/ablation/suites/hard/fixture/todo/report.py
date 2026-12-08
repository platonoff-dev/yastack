"""Read-only summaries: projects, contexts, agenda, overdue."""

import re

from todo.dates import days_between
from todo.query import visible
from todo.render import render


def _count(tasks, pattern):
    counts = {}
    for t in tasks:
        if not t.done:
            for name in re.findall(pattern, render(t)):
                counts[name] = counts.get(name, 0) + 1
    return [f"{name} {n}" for name, n in sorted(counts.items())]


def projects(tasks):
    """Each project of an open task, with the number of open tasks in it."""
    return _count(tasks, r"\+(\w+)") or ["No projects."]


def contexts(tasks):
    """Each context of an open task, with the number of open tasks in it."""
    return _count(tasks, r"@(\w+)") or ["No contexts."]


def agenda(tasks, today):
    """Visible tasks with a due date, grouped by month."""
    lines, month = [], None
    due = sorted((t for t in tasks if visible(t, today) and t.due), key=lambda t: (t.due, t.id))
    for t in due:
        if t.due[:7] != month:
            month = t.due[:7]
            lines.append(month)
        lines.append(f"  {t.due[8:]}  {t.id} {render(t)}")
    return lines or ["Nothing due."]


def overdue(tasks, today):
    """Open tasks whose due date has passed, oldest first."""
    late = sorted(
        (t for t in tasks if not t.done and t.due and t.due < today), key=lambda t: (t.due, t.id)
    )
    return [f"{t.id} {render(t)} ({days_between(t.due, today)}d late)" for t in late] or [
        "Nothing overdue."
    ]
