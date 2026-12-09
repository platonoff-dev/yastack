"""Sort orders for `todo list --sort`."""

FIELDS = {"due": "due", "created": "created"}


def sort_tasks(tasks, by="priority"):
    if by == "priority":
        return sorted(tasks, key=lambda t: (t.priority or "~", t.due or "~", t.id))
    if by == "id":
        return sorted(tasks, key=lambda t: t.id)
    field = FIELDS[by]
    return sorted(tasks, key=lambda t: (getattr(t, field) or "~", t.id))
