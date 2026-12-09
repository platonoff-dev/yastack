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
            names.add(line)
    return names


def shopping_list(recipes: list[Recipe], have: set[str] | None = None) -> list[Item]:
    have = have or set()
    merged: dict[tuple[str, str], Item] = {}
    unquantified: dict[str, Item] = {}
    for recipe in recipes:
        for ingredient in recipe.ingredients:
            name = ingredient.name
            if name in have:
                continue
            if ingredient.amount is None:
                unquantified.setdefault(name, Item(name, COUNT, None))
                continue
            dim = dimension(ingredient.unit)
            item = merged.setdefault((name, dim), Item(name, dim, Fraction(0)))
            # A range counts as its upper end.
            item.total += to_base(ingredient.amount.upper, ingredient.unit)
    items = sorted(merged.values(), key=lambda i: (i.name.lower(), i.dimension))
    for item in items:
        if item.dimension == COUNT:
            # Summed first, then rounded up: you can't buy half an egg.
            item.total = Fraction(math.ceil(item.total))
    return items + sorted(unquantified.values(), key=lambda i: i.name.lower())
