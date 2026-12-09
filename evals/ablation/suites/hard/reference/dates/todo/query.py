"""Filter terms for `todo list`. See "Listing" in README.md."""

import operator
import re

from todo.dates import parse as parse_date
from todo.model import TodoError
from todo.render import render

DATE_FILTER = re.compile(r"(due|t|created)(<=|>=|<|>|=)(.*)")
FIELDS = {"due": "due", "t": "threshold", "created": "created"}
OPS = {
    "<": operator.lt,
    "<=": operator.le,
    ">": operator.gt,
    ">=": operator.ge,
    "=": operator.eq,
}


def visible(task, today):
    """Open, and not hidden by a threshold date in the future."""
    return not task.done and (task.threshold is None or task.threshold <= today)


def check(terms):
    for term in terms:
        m = DATE_FILTER.fullmatch(term)
        if m and not parse_date(m[3]):
            raise TodoError(f"bad date in filter: {term}")


def matches(task, terms):
    for term in terms:
        m = DATE_FILTER.fullmatch(term)
        if m:
            value = getattr(task, FIELDS[m[1]])
            if value is None or not OPS[m[2]](value, parse_date(m[3])):
                return False
        elif term.startswith("+") and len(term) > 1:
            if term[1:] not in task.projects:
                return False
        elif term.startswith("@") and len(term) > 1:
            if term[1:] not in task.contexts:
                return False
        elif term.lower() not in render(task).lower():
            return False
    return True
