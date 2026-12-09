"""Dates in the todo file are ISO strings, YYYY-MM-DD."""

import datetime as dt
import os
import re

ISO = re.compile(r"\d{4}-\d{2}-\d{2}")


def today():
    """Today's date as YYYY-MM-DD. The TODO_TODAY environment variable overrides the clock."""
    return os.environ.get("TODO_TODAY") or dt.date.today().isoformat()


def valid(text):
    """Return text if it is a real calendar date written as YYYY-MM-DD, else None."""
    if not ISO.fullmatch(text):
        return None
    try:
        dt.date.fromisoformat(text)
    except ValueError:
        return None
    return text


def days_between(start, end):
    """Whole days from start to end, both YYYY-MM-DD."""
    return (dt.date.fromisoformat(end) - dt.date.fromisoformat(start)).days
