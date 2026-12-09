"""Reading .recipe files. README.md describes the format."""

import re

from .model import Ingredient, LarderError, Recipe
from .quantity import take_amount
from .units import canonical


class RecipeError(LarderError):
    def __init__(self, line: int, message: str):
        super().__init__(f"line {line}: {message}")
        self.line = line
        self.message = message


def _drop_words(text: str, n: int) -> str:
    """`text` without its first `n` words, keeping the spacing of the rest."""
    for _ in range(n):
        parts = text.split(None, 1)
        text = parts[1] if len(parts) > 1 else ""
    return text.strip()


def parse_ingredient(text: str, line: int = 0) -> Ingredient:
    """'1 1/2 cup buttermilk, cold' -> Ingredient(Amount(3/2), 'cup', 'buttermilk', 'cold')."""
    body, comma, note = text.partition(",")
    note = note.strip() if comma and note.strip() else None
    words = body.split()
    amount, used = take_amount(words)
    if amount is None:
        name = body.strip()
        if not name:
            raise RecipeError(line, "empty ingredient")
        return Ingredient(None, None, name, note)
    unit = canonical(words[used]) if len(words) > used else None
    if unit is not None:
        used += 1
    name = _drop_words(body, used)
    if not name:
        raise RecipeError(line, f"missing ingredient name in {text.strip()!r}")
    return Ingredient(amount, unit, name, note)


def parse_recipe(text: str, slug: str) -> Recipe:
    lines = text.splitlines()
    header: dict[str, tuple[int, str]] = {}
    i = 0
    # The header is `key: value` lines up to the first blank line.
    while i < len(lines) and lines[i].strip():
        key, sep, value = lines[i].partition(":")
        if not sep:
            raise RecipeError(i + 1, f"expected 'key: value', got {lines[i].strip()!r}")
        header[key.strip().lower()] = (i + 1, value.strip())
        i += 1

    title = header.get("title", (1, ""))[1]
    if not title:
        raise RecipeError(1, "missing title")
    serves_line, serves_text = header.get("serves", (0, "1"))
    if not re.fullmatch(r"[0-9]+", serves_text) or int(serves_text) < 1:
        raise RecipeError(serves_line, f"serves must be a positive whole number: {serves_text!r}")
    tags = [t.strip().lower() for t in header.get("tags", (0, ""))[1].split(",") if t.strip()]

    section = None
    ingredients, method = [], []
    for n, line in enumerate(lines[i:], start=i + 1):
        stripped = line.strip()
        if stripped.lower() in ("ingredients:", "method:"):
            section = stripped[:-1].lower()
        elif not stripped:
            continue
        elif section == "ingredients":
            if not stripped.startswith("- "):
                raise RecipeError(n, f"ingredient lines start with '- ': {stripped!r}")
            ingredients.append(parse_ingredient(stripped[2:], n))
        elif section == "method":
            method.append(stripped)
        # Text before the first section is free text (notes, sources) and is ignored.

    return Recipe(slug, title, int(serves_text), tags, ingredients, method)
