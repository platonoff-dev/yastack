"""Move done tasks out of the todo file into done.txt next to it."""

import pathlib

from todo import store
from todo.render import render


def archive(path):
    tasks = store.load(path)
    done = [t for t in tasks if t.done]
    if done:
        with pathlib.Path(path).with_name("done.txt").open("a") as f:
            f.writelines(render(t) + "\n" for t in done)
        store.save(path, [t for t in tasks if not t.done])
    return [f"Archived {len(done)} tasks to done.txt."]
