"""Fail when docs/usage/<command>.txt differs from `python3 -m tally <command> --help`."""

import difflib
import os
import subprocess
import sys
from pathlib import Path

env = dict(os.environ, COLUMNS="80", NO_COLOR="1")
stale = 0
for doc in sorted(Path("docs/usage").glob("*.txt")):
    cmd = [sys.executable, "-m", "tally", doc.stem, "--help"]
    out = subprocess.run(cmd, capture_output=True, text=True, env=env, check=True).stdout
    if out != doc.read_text():
        stale += 1
        print(f"{doc} is out of date with `tally {doc.stem} --help`:")
        diff = difflib.unified_diff(
            doc.read_text().splitlines(), out.splitlines(), str(doc), "--help", lineterm=""
        )
        print("\n".join(diff))
print(f"{stale} stale usage file(s)" if stale else "usage docs are up to date")
sys.exit(1 if stale else 0)
