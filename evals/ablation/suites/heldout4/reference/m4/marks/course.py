"""Load and check the JSON course file."""

import json
import pathlib

from .model import Category, Course, GradebookError

DEFAULT_SCALE = (("A", 90.0), ("B", 80.0), ("C", 70.0), ("D", 60.0))


def _is_number(value):
    return isinstance(value, int | float) and not isinstance(value, bool)


def load_course(path):
    try:
        text = pathlib.Path(path).read_text(encoding="utf-8")
    except OSError as e:
        raise GradebookError(f"cannot read course file {path}: {e.strerror}") from None
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise GradebookError(f"course file is not valid JSON: {e.msg} (line {e.lineno})") from None
    return parse_course(data)


def parse_course(data):
    if not isinstance(data, dict):
        raise GradebookError("course file must be a JSON object")
    cats = data.get("categories")
    if not isinstance(cats, dict) or not cats:
        raise GradebookError('course file needs a non-empty "categories" object')
    categories = []
    for name, spec in cats.items():
        if not isinstance(spec, dict):
            raise GradebookError(f"category {name}: expected an object")
        weight = spec.get("weight")
        if not _is_number(weight) or weight <= 0:
            raise GradebookError(f"category {name}: weight must be a positive number")
        drop = spec.get("drop_lowest", 0)
        if not isinstance(drop, int) or isinstance(drop, bool) or drop < 0:
            raise GradebookError(f"category {name}: drop_lowest must be a whole number >= 0")
        categories.append(Category(name, float(weight), drop))
    penalty = data.get("late_penalty", 10)
    if not _is_number(penalty) or penalty < 0:
        raise GradebookError("late_penalty must be a number >= 0")
    return Course(tuple(categories), _parse_scale(data.get("scale")), float(penalty))


def _parse_scale(scale):
    if scale is None:
        return DEFAULT_SCALE
    if not isinstance(scale, dict) or not scale:
        raise GradebookError("scale must be a non-empty object of letter: cutoff")
    for letter, cutoff in scale.items():
        if not _is_number(cutoff):
            raise GradebookError(f"scale {letter}: cutoff must be a number")
    pairs = [(letter, float(cutoff)) for letter, cutoff in scale.items()]
    return tuple(sorted(pairs, key=lambda pair: -pair[1]))
