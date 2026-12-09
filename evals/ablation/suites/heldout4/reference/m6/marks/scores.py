"""Read the scores CSV."""

import csv
import math
import pathlib

from .model import GradebookError, Score

COLUMNS = ("student", "category", "item", "score", "max")


def load_scores(path, course):
    try:
        with pathlib.Path(path).open(encoding="utf-8-sig", newline="") as f:
            return parse_scores(f, course)
    except OSError as e:
        raise GradebookError(f"cannot read scores file {path}: {e.strerror}") from None
    except UnicodeDecodeError:
        raise GradebookError("scores file is not UTF-8") from None


def _number(text, what, line):
    try:
        value = float(text)
    except ValueError:
        raise GradebookError(f"line {line}: {what} is not a number: {text!r}") from None
    if not math.isfinite(value):
        raise GradebookError(f"line {line}: {what} is not a number: {text!r}")
    return value


def parse_scores(lines, course):
    reader = csv.DictReader(lines)
    header = [name.strip() for name in reader.fieldnames or []]
    for column in COLUMNS:
        if column not in header:
            raise GradebookError(f"scores file is missing column: {column}")
    reader.fieldnames = header
    scores = []
    for row in reader:
        line = reader.line_num
        cell = {column: (row.get(column) or "").strip() for column in COLUMNS}
        if not cell["student"]:
            raise GradebookError(f"line {line}: student is empty")
        if course.category(cell["category"]) is None:
            raise GradebookError(f"line {line}: unknown category: {cell['category']!r}")
        if not cell["item"]:
            raise GradebookError(f"line {line}: item is empty")
        max_points = _number(cell["max"], "max", line)
        if max_points <= 0:
            raise GradebookError(f"line {line}: max must be positive")
        fields = (line, cell["student"], cell["category"], cell["item"])
        raw = cell["score"]
        if raw.upper() == "EX":
            scores.append(Score(*fields, 0.0, max_points, excused=True))
        elif raw == "":
            scores.append(Score(*fields, 0.0, max_points, missing=True))
        else:
            points = _number(raw, "score", line)
            if points < 0:
                raise GradebookError(f"line {line}: score must not be negative")
            scores.append(Score(*fields, points, max_points))
    return scores
