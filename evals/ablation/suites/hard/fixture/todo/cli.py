import argparse
import os
import sys

from todo import archive, dates, edit, export, report, store
from todo.model import TodoError
from todo.order import sort_tasks
from todo.query import check, matches, visible
from todo.render import render


def parser():
    p = argparse.ArgumentParser(prog="todo", description="Plain-text todo list manager.")
    p.add_argument("--file", default=os.environ.get("TODO_FILE", "todo.txt"), help="the todo file")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("add", help="add a task").add_argument("text", nargs="+")
    ls = sub.add_parser("list", help="list open tasks")
    ls.add_argument("terms", nargs="*", help="filter terms")
    ls.add_argument("--all", action="store_true", help="include done and future tasks")
    ls.add_argument("--sort", choices=["priority", "due", "created", "id"], default="priority")
    sub.add_parser("done", help="complete tasks").add_argument("ids", nargs="+", type=int)
    pri = sub.add_parser("pri", help="set a task's priority")
    pri.add_argument("id", type=int)
    pri.add_argument("priority")
    sub.add_parser("depri", help="remove a task's priority").add_argument("id", type=int)
    ren = sub.add_parser("rename-project", help="rename a project in every task")
    ren.add_argument("old")
    ren.add_argument("new")
    for name in ("projects", "contexts", "agenda", "overdue", "archive", "export"):
        sub.add_parser(name)
    return p


def run(args, today):
    path = args.file
    if args.cmd == "add":
        return edit.add(path, " ".join(args.text), today)
    if args.cmd == "done":
        return edit.done(path, args.ids, today)
    if args.cmd == "pri":
        return edit.pri(path, args.id, args.priority)
    if args.cmd == "depri":
        return edit.depri(path, args.id)
    if args.cmd == "rename-project":
        return edit.rename_project(path, args.old.lstrip("+"), args.new.lstrip("+"))
    if args.cmd == "archive":
        return archive.archive(path)
    tasks = store.load(path)
    if args.cmd == "list":
        check(args.terms)
        shown = [t for t in tasks if (args.all or visible(t, today)) and matches(t, args.terms)]
        return [f"{t.id} {render(t)}" for t in sort_tasks(shown, args.sort)] or ["No tasks."]
    if args.cmd == "projects":
        return report.projects(tasks)
    if args.cmd == "contexts":
        return report.contexts(tasks)
    if args.cmd == "agenda":
        return report.agenda(tasks, today)
    if args.cmd == "overdue":
        return report.overdue(tasks, today)
    return [export.export(tasks)]


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        lines = run(args, dates.today())
    except TodoError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print("\n".join(lines))
    return 0
