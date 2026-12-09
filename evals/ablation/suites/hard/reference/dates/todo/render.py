"""Turn a Task back into a line of the todo file."""


def render(task):
    parts = []
    if task.done:
        parts.append("x")
        if task.completed:
            parts.append(task.completed.isoformat())
    elif task.priority:
        parts.append(f"({task.priority})")
    if task.created:
        parts.append(task.created.isoformat())
    if task.text:
        parts.append(task.text)
    parts += [f"{k}:{v}" for k, v in task.tags.items()]
    return " ".join(parts)
