"""`todo export`: every task as JSON, for scripts."""

import dataclasses
import datetime as dt
import json


def export(tasks):
    return json.dumps([dataclasses.asdict(t) for t in tasks], indent=2, default=dt.date.isoformat)
