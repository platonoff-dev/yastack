"""Commands that change the todo file."""

import re

from todo import store
from todo.model import TodoError
from todo.parse import parse_line
from todo.render import render

LETTER = re.compile(r"[A-Z]")


def _find(tasks, ids):
    by_id = {t.id: t for t in tasks}
    for i in ids:
        if i not in by_id:
            raise TodoError(f"no task {i}")
    return [by_id[i] for i in ids]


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
    tasks = store.load(path)
    chosen = _find(tasks, ids)
    for t in chosen:
        if t.done:
            raise TodoError(f"task {t.id} is already done")
    out = []
    for t in chosen:
        t.done, t.completed = True, today
        if t.priority:
            t.tags["pri"], t.priority = t.priority, None
        out.append(f"Completed {t.id}: {render(t)}")
    store.save(path, tasks)
    return out


def pri(path, id, letter):
    if not LETTER.fullmatch(letter):
        raise TodoError(f"priority must be a letter A-Z, not {letter!r}")
    tasks = store.load(path)
    (t,) = _find(tasks, [id])
    if t.done:
        raise TodoError(f"task {id} is done")
    t.priority = letter
    store.save(path, tasks)
    return [f"{t.id} {render(t)}"]


def depri(path, id):
    tasks = store.load(path)
    (t,) = _find(tasks, [id])
    t.priority = None
    store.save(path, tasks)
    return [f"{t.id} {render(t)}"]


def rename_project(path, old, new):
    tasks = store.load(path)
    pattern = re.compile(r"(?<!\S)\+" + re.escape(old) + r"(?!\S)")
    count = 0
    for i, t in enumerate(tasks):
        line = render(t)
        changed = pattern.sub(lambda _: "+" + new, line)
        if changed != line:
            tasks[i] = parse_line(changed, t.id)
            count += 1
    store.save(path, tasks)
    return [f"Renamed +{old} to +{new} in {count} tasks."]
