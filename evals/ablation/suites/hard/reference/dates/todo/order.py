"""Sort orders for `todo list --sort`."""

import datetime as dt

FIELDS = {"due": "due", "created": "created"}


def _last(value):
    """Sort key for an optional date: missing dates after every real one."""
    return (value is None, value or dt.date.min)


def sort_tasks(tasks, by="priority"):
    if by == "priority":
        return sorted(tasks, key=lambda t: (t.priority or "~", _last(t.due), t.id))
    if by == "id":
        return sorted(tasks, key=lambda t: t.id)
    field = FIELDS[by]
    return sorted(tasks, key=lambda t: (_last(getattr(t, field)), t.id))
