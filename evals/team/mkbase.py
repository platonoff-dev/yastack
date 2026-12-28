#!/usr/bin/env python3
"""Write a parentless commit that holds only a case's project, and print its SHA.

Usage: mkbase.py <todo|marks|both>

Touches no branch and no working tree. Check the commit out in the parent thread's worktree while
you start the runs: a `worktree` delegate starts from the parent's commit, and a local delegate
can't be sent to another project. `both` holds the two tools as todo-cli/ and marks-cli/.
"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SUITES = Path(__file__).resolve().parent.parent / "ablation/suites"
FIXTURES = {"todo": SUITES / "hard/fixture", "marks": SUITES / "heldout4/fixture"}
ROOT_NOTES = """# tools

Two independent command-line tools. Each has its own README, AGENTS.md, and tests.

- `todo-cli/`: plain-text todo list manager.
- `marks-cli/`: course grades from a CSV of scores.

Run a tool and its tests from its own directory.
"""


def main():
    case = sys.argv[1]
    git_dir = subprocess.run(
        ["git", "rev-parse", "--absolute-git-dir"], capture_output=True, text=True, check=True
    ).stdout.strip()
    with tempfile.TemporaryDirectory() as d:
        tree = Path(d) / "tree"
        skip = shutil.ignore_patterns("__pycache__")
        if case == "both":
            for name, fixture in FIXTURES.items():
                shutil.copytree(fixture, tree / f"{name}-cli", ignore=skip)
            for name in ("README.md", "AGENTS.md", "CLAUDE.md"):
                (tree / name).write_text(ROOT_NOTES)
        else:
            shutil.copytree(FIXTURES[case], tree, ignore=skip)
        env = dict(os.environ, GIT_DIR=git_dir, GIT_WORK_TREE=str(tree))
        env["GIT_INDEX_FILE"] = f"{d}/index"
        for role in ("AUTHOR", "COMMITTER"):
            env |= {f"GIT_{role}_NAME": "dev", f"GIT_{role}_EMAIL": "dev@example.invalid"}

        def git(*args):
            run = subprocess.run(
                ["git", *args], cwd=tree, env=env, capture_output=True, text=True, check=True
            )
            return run.stdout.strip()

        git("add", "-A")
        print(git("commit-tree", git("write-tree"), "-m", "initial import"))


if __name__ == "__main__":
    main()
