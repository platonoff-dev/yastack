"""`larder check`: report problems in every recipe of a box."""

import pathlib
from collections import Counter

from .box import recipe_files
from .parse import RecipeError, parse_recipe


def check_box(root: pathlib.Path) -> tuple[int, list[str]]:
    """The number of recipe files and the problems found in them."""
    files = recipe_files(root)
    problems = []
    for file in files:
        try:
            recipe = parse_recipe(file.read_text(encoding="utf-8"), file.stem)
        except RecipeError as e:
            problems.append(f"{file.name}:{e.line}: {e.message}")
            continue
        if not recipe.ingredients:
            problems.append(f"{file.name}: no ingredients")
        if not recipe.method:
            problems.append(f"{file.name}: no method")
        for ingredient, times in Counter(recipe.ingredients).items():
            if times > 1:
                problems.append(f"{file.name}: {ingredient.name!r} is listed {times} times")
    return len(files), problems
