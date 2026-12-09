"""Text and JSON output for the commands."""

from .model import Recipe
from .quantity import format_amount, format_metric
from .shopping import Item
from .units import COUNT

INGREDIENT_FIELDS = ("amount", "unit", "name", "note")


def ingredient_line(ingredient: tuple) -> str:
    amount, unit, name, note = ingredient
    parts = []
    if amount is not None:
        parts.append(format_amount(amount, unit))
    if unit is not None:
        parts.append(unit)
    parts.append(name)
    text = " ".join(parts)
    return f"{text}, {note}" if note else text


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


def render_tags(counts: dict[str, int]) -> str:
    width = max((len(tag) for tag in counts), default=0)
    return "".join(f"{tag:<{width}}  {n}\n" for tag, n in counts.items())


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
    ingredients = []
    for ingredient in recipe.ingredients:
        entry = dict(zip(INGREDIENT_FIELDS, ingredient, strict=True))
        if entry["amount"] is not None:
            entry["amount"] = format_amount(entry["amount"], entry["unit"])
        ingredients.append(entry)
    return {**recipe_summary(recipe), "ingredients": ingredients, "method": recipe.method}
