"""Move done tasks out of the todo file into done.txt next to it, lines unchanged."""

import pathlib

from todo import store


def archive(path):
    lines = store.read_lines(path)
    done = {t.id for t in store.load(path) if t.done}
    if done:
        with pathlib.Path(path).with_name("done.txt").open("a") as f:
            f.writelines(lines[i - 1] + "\n" for i in sorted(done))
        store.write_lines(path, [x for i, x in enumerate(lines, 1) if i not in done])
    return [f"Archived {len(done)} tasks to done.txt."]
