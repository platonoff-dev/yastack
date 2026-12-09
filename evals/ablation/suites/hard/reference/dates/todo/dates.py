"""Dates in the todo file are written YYYY-MM-DD and held as datetime.date."""

import datetime as dt
import os
import re

ISO = re.compile(r"\d{4}-\d{2}-\d{2}")


def today():
    """Today's date. The TODO_TODAY environment variable (YYYY-MM-DD) overrides the clock."""
    env = os.environ.get("TODO_TODAY")
    return dt.date.fromisoformat(env) if env else dt.date.today()


def parse(text):
    """The date text names if it is a real calendar date written as YYYY-MM-DD, else None."""
    if not ISO.fullmatch(text):
        return None
    try:
        return dt.date.fromisoformat(text)
    except ValueError:
        return None
