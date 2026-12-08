"""Commands that change the todo file. Each edits the text of the lines it changes, so the rest
of the file, and the parts of a line the command does not touch, stay byte for byte."""

import re

from todo import store
from todo.model import TodoError
from todo.parse import parse_line

LETTER = re.compile(r"[A-Z]")
PRIORITY = re.compile(r"(\s*)\(([A-Z])\) +")


def _find(tasks, ids):
    by_id = {t.id: t for t in tasks}
    for i in ids:
        if i not in by_id:
            raise TodoError(f"no task {i}")
    return [by_id[i] for i in ids]


def _split_priority(line):
    """(indent, priority or None, rest of the line)."""
    m = PRIORITY.match(line)
    if m:
        return m[1], m[2], line[m.end() :]
    rest = line.lstrip()
    return line[: len(line) - len(rest)], None, rest


def add(path, text, today):
    line = text.strip()
    if not line:
        raise TodoError("nothing to add")
    if parse_line(line, 0).created is None:
        m = re.match(r"\([A-Z]\) +", line)
        cut = m.end() if m else 0
        line = f"{line[:cut]}{today} {line[cut:]}"
    n = store.append(path, line)
    return [f"Added {n}: {line}"]


def done(path, ids, today):
    lines = store.read_lines(path)
    chosen = _find(store.load(path), ids)
    for t in chosen:
        if t.done:
            raise TodoError(f"task {t.id} is already done")
    out = []
    for t in chosen:
        indent, priority, rest = _split_priority(lines[t.id - 1])
        line = f"{indent}x {today} {rest}"
        if priority:
            line = f"{line.rstrip()} pri:{priority}"
        lines[t.id - 1] = line
        out.append(f"Completed {t.id}: {line.strip()}")
    store.write_lines(path, lines)
    return out


def pri(path, id, letter):
    if not LETTER.fullmatch(letter):
        raise TodoError(f"priority must be a letter A-Z, not {letter!r}")
    lines = store.read_lines(path)
    (t,) = _find(store.load(path), [id])
    if t.done:
        raise TodoError(f"task {id} is done")
    indent, _, rest = _split_priority(lines[id - 1])
    lines[id - 1] = f"{indent}({letter}) {rest}"
    store.write_lines(path, lines)
    return [f"{id} {lines[id - 1].strip()}"]


def depri(path, id):
    lines = store.read_lines(path)
    _find(store.load(path), [id])
    indent, _, rest = _split_priority(lines[id - 1])
    lines[id - 1] = indent + rest
    store.write_lines(path, lines)
    return [f"{id} {lines[id - 1].strip()}"]


def rename_project(path, old, new):
    lines = store.read_lines(path)
    pattern = re.compile(r"\+" + old + r"\b")
    count = 0
    for t in store.load(path):
        changed = pattern.sub("+" + new, lines[t.id - 1])
        if changed != lines[t.id - 1]:
            lines[t.id - 1] = changed
            count += 1
    store.write_lines(path, lines)
    return [f"Renamed +{old} to +{new} in {count} tasks."]
