"""Read and write the todo file."""

import pathlib

from todo.parse import parse_line
from todo.render import render


def is_task(line):
    return bool(line.strip()) and not line.lstrip().startswith("#")


def load(path):
    """The tasks in path; a task's id is its line number. Blank lines and # comments are not."""
    p = pathlib.Path(path)
    if not p.exists():
        return []
    lines = p.read_text().splitlines()
    return [parse_line(line, n) for n, line in enumerate(lines, 1) if is_task(line)]


def save(path, tasks):
    """Write tasks back to path, in id order."""
    text = "".join(render(t) + "\n" for t in sorted(tasks, key=lambda t: t.id))
    pathlib.Path(path).write_text(text)


def append(path, line):
    """Append one line to path without rewriting it, and return the new line's number."""
    p = pathlib.Path(path)
    text = p.read_text() if p.exists() else ""
    if text and not text.endswith("\n"):
        text += "\n"
    p.write_text(text + line + "\n")
    return len(text.splitlines()) + 1
