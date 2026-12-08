"""Commands that change the todo file."""

import calendar
import datetime as dt
import re

from todo import store
from todo.dates import days_between
from todo.model import Task, TodoError
from todo.parse import parse_line
from todo.render import render

LETTER = re.compile(r"[A-Z]")
REC = re.compile(r"(\+?)([1-9]\d*)([dwmy])")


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


def _rec(task):
    """The task's (strict, count, unit), None if it does not recur. Raises on a bad rec: tag."""
    if "rec" not in task.tags:
        return None
    m = REC.fullmatch(task.tags["rec"])
    if not m:
        raise TodoError(f"task {task.id}: bad rec:{task.tags['rec']}")
    return bool(m[1]), int(m[2]), m[3]


def _shift(day, count, unit):
    d = dt.date.fromisoformat(day)
    if unit in "dw":
        return (d + dt.timedelta(days=count * (7 if unit == "w" else 1))).isoformat()
    months = d.month - 1 + count * (12 if unit == "y" else 1)
    year, month = d.year + months // 12, months % 12 + 1
    last = calendar.monthrange(year, month)[1]
    return dt.date(year, month, min(d.day, last)).isoformat()


def _next(task, rec, today, id):
    strict, count, unit = rec
    tags = {k: v for k, v in task.tags.items() if k != "pri"}
    due = _shift(task.due if strict and task.due else today, count, unit)
    if task.threshold:
        if task.due:
            gap = days_between(task.threshold, task.due)
            tags["t"] = (dt.date.fromisoformat(due) - dt.timedelta(days=gap)).isoformat()
        else:
            tags["t"] = _shift(task.threshold, count, unit)
    tags["due"] = due
    line = render(Task(id=id, text=task.text, priority=task.priority, created=today, tags=tags))
    return parse_line(line, id)


def done(path, ids, today):
    tasks = store.load(path)
    chosen = _find(tasks, ids)
    for t in chosen:
        if t.done:
            raise TodoError(f"task {t.id} is already done")
    recs = [_rec(t) for t in chosen]
    out, added = [], []
    for t, rec in zip(chosen, recs, strict=True):
        if rec:
            added.append((t, _next(t, rec, today, 0)))
        t.done, t.completed = True, today
        if t.priority:
            t.tags["pri"], t.priority = t.priority, None
        out.append(f"Completed {t.id}: {render(t)}")
        if rec:
            new = added[-1][1]
            new.id = max(x.id for x in tasks) + 1
            tasks.append(new)
            # save() writes tasks only, one per line, so the new task lands on line len(tasks).
            out.append(f"Recurs as {len(tasks)}: {render(new)}")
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
    pattern = re.compile(r"\+" + old + r"\b")
    count = 0
    for i, t in enumerate(tasks):
        line = render(t)
        changed = pattern.sub("+" + new, line)
        if changed != line:
            tasks[i] = parse_line(changed, t.id)
            count += 1
    store.save(path, tasks)
    return [f"Renamed +{old} to +{new} in {count} tasks."]
