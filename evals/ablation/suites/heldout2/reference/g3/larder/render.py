"""Text and JSON output for the commands."""

from .model import Ingredient, Recipe
from .quantity import format_amount, format_metric
from .shopping import Item
from .units import COUNT


def ingredient_line(ingredient: Ingredient) -> str:
    parts = []
    if ingredient.amount is not None:
        parts.append(format_amount(ingredient.amount, ingredient.unit))
    if ingredient.unit is not None:
        parts.append(ingredient.unit)
    parts.append(ingredient.name)
    text = " ".join(parts)
    return f"{text}, {ingredient.note}" if ingredient.note else text


def render_recipe(recipe: Recipe) -> str:
    head = f"Serves {recipe.serves}."
    if recipe.tags:
        head += " Tags: " + ", ".join(recipe.tags)
    out = [recipe.title, head, "", "Ingredients"]
    out += [f"- {ingredient_line(i)}" for i in recipe.ingredients]
    if recipe.method:
        out += ["", "Method", *recipe.method]
    return "\n".join(out) + "\n"


def render_list(recipes: list[Recipe]) -> str:
    width = max((len(r.slug) for r in recipes), default=0)
    lines = []
    for r in recipes:
        line = f"{r.slug:<{width}}  {r.title}"
        if r.tags:
            line += f"  [{', '.join(r.tags)}]"
        lines.append(line)
    return "".join(line + "\n" for line in lines)


def recipe_summary(recipe: Recipe) -> dict:
    return {
        "slug": recipe.slug,
        "title": recipe.title,
        "serves": recipe.serves,
        "tags": recipe.tags,
    }


def render_shopping(items: list[Item]) -> str:
    lines = []
    for item in items:
        if item.total is None:
            lines.append(f"- {item.name}")
        elif item.dimension == COUNT:
            lines.append(f"- {item.total} {item.name}")
        else:
            lines.append(f"- {format_metric(item.total, item.dimension)} {item.name}")
    return "".join(line + "\n" for line in lines)


def recipe_json(recipe: Recipe) -> dict:
    ingredients = [
        {
            "amount": None if i.amount is None else format_amount(i.amount, i.unit),
            "unit": i.unit,
            "name": i.name,
            "note": i.note,
        }
        for i in recipe.ingredients
    ]
    return {**recipe_summary(recipe), "ingredients": ingredients, "method": recipe.method}
