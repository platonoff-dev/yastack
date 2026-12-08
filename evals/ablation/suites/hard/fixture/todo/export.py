"""`todo export`: every task as JSON, for scripts."""

import dataclasses
import json


def export(tasks):
    return json.dumps([dataclasses.asdict(t) for t in tasks], indent=2)
