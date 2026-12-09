"""Parse one line of a todo file into a Task. See "File format" in README.md."""

import re

from todo.dates import parse as parse_date
from todo.model import Task

PRIORITY = re.compile(r"\(([A-Z])\) +")
DATE = re.compile(r"(\d{4}-\d{2}-\d{2}) +")
TAG = re.compile(r"([A-Za-z][A-Za-z0-9_-]*):([^/\s]\S*)")
PROJECT = re.compile(r"(?:^|\s)\+(\w+)")
CONTEXT = re.compile(r"(?:^|\s)@(\w+)")


def _date(rest):
    m = DATE.match(rest)
    date = parse_date(m[1]) if m else None
    if date:
        return date, rest[m.end() :]
    return None, rest


def parse_line(line, id):
    """Parse `line`, the text of line number `id` in the file, into a Task."""
    rest = line.strip()
    task = Task(id=id, text="")
    if rest.startswith("x "):
        task.done = True
        task.completed, rest = _date(rest[2:].lstrip())
    else:
        m = PRIORITY.match(rest)
        if m:
            task.priority, rest = m[1], rest[m.end() :]
    task.created, rest = _date(rest)
    words = []
    for word in rest.split():
        m = TAG.fullmatch(word)
        if m:
            task.tags[m[1]] = m[2]
        else:
            words.append(word)
    task.text = " ".join(words)
    task.due = parse_date(task.tags.get("due", ""))
    task.threshold = parse_date(task.tags.get("t", ""))
    task.projects = PROJECT.findall(task.text)
    task.contexts = CONTEXT.findall(task.text)
    return task
