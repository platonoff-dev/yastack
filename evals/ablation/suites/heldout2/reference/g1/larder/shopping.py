"""The shopping list: the ingredients of several recipes, merged, in metric."""

import math
import pathlib
from dataclasses import dataclass
from fractions import Fraction

from .model import LarderError, Recipe
from .units import COUNT, dimension, to_base


@dataclass
class Item:
    name: str
    dimension: str
    total: Fraction | None  # g, ml, or pieces; None when unquantified


def name_key(name: str) -> str:
    """Ingredient names match ignoring case and runs of spaces."""
    return " ".join(name.split()).casefold()


def read_pantry(path: str) -> set[str]:
    """Names in a --have file: one per line, blank lines and # comments ignored."""
    try:
        text = pathlib.Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        raise LarderError(f"no pantry file at {path}") from None
    names = set()
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            names.add(name_key(line))
    return names


def shopping_list(recipes: list[Recipe], have: set[str] | None = None) -> list[Item]:
    have = {name_key(name) for name in have or ()}
    merged: dict[tuple[str, str], Item] = {}
    unquantified: dict[str, Item] = {}
    for recipe in recipes:
        for amount, unit, name, _note in recipe.ingredients:
            key = name_key(name)
            if key in have:
                continue
            if amount is None:
                unquantified.setdefault(key, Item(name, COUNT, None))
                continue
            dim = dimension(unit)
            # The first recipe to list an ingredient names its line.
            item = merged.setdefault((key, dim), Item(name, dim, Fraction(0)))
            # A range counts as its upper end.
            item.total += to_base(amount.upper, unit)
    items = sorted(merged.values(), key=lambda i: (i.name.lower(), i.dimension))
    for item in items:
        if item.dimension == COUNT:
            # Summed first, then rounded up: you can't buy half an egg.
            item.total = Fraction(math.ceil(item.total))
    return items + sorted(unquantified.values(), key=lambda i: i.name.lower())
