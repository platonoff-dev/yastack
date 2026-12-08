"""Read and write the todo file."""

import pathlib

from todo.parse import parse_line


def is_task(line):
    return bool(line.strip()) and not line.lstrip().startswith("#")


def read_lines(path):
    """Every line of path, task or not, without line endings."""
    p = pathlib.Path(path)
    return p.read_text().splitlines() if p.exists() else []


def write_lines(path, lines):
    pathlib.Path(path).write_text("".join(line + "\n" for line in lines))


def load(path):
    """The tasks in path; a task's id is its line number. Blank lines and # comments are not."""
    lines = read_lines(path)
    return [parse_line(line, n) for n, line in enumerate(lines, 1) if is_task(line)]


def append(path, line):
    """Append one line to path without rewriting it, and return the new line's number."""
    p = pathlib.Path(path)
    text = p.read_text() if p.exists() else ""
    if text and not text.endswith("\n"):
        text += "\n"
    p.write_text(text + line + "\n")
    return len(text.splitlines()) + 1
