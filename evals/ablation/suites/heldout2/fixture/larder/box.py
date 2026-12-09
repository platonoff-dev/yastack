"""A recipe box: a directory of .recipe files."""

import os
import pathlib

from .model import LarderError, Recipe
from .parse import RecipeError, parse_recipe

DEFAULT_BOX = "recipes"


def box_path(option: str | None) -> pathlib.Path:
    """The box to use: --box, then $LARDER_BOX, then ./recipes."""
    return pathlib.Path(option or os.environ.get("LARDER_BOX") or DEFAULT_BOX)


def recipe_files(root: pathlib.Path) -> list[pathlib.Path]:
    if not root.is_dir():
        raise LarderError(f"no recipe box at {root}")
    return sorted(root.glob("*.recipe"))


def load_box(root: pathlib.Path) -> list[Recipe]:
    """Every recipe in the box, sorted by title ignoring case."""
    recipes = []
    for file in recipe_files(root):
        try:
            recipes.append(parse_recipe(file.read_text(encoding="utf-8"), file.stem))
        except RecipeError as e:
            raise LarderError(f"{file.name}: {e}") from None
    return sorted(recipes, key=lambda r: r.title.lower())


def find(recipes: list[Recipe], slug: str) -> Recipe:
    for recipe in recipes:
        if recipe.slug == slug:
            return recipe
    raise LarderError(f"no recipe named {slug!r}")
