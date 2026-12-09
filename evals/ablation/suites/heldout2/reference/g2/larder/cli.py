"""Command line: python3 -m larder <command> [--box DIR] ..."""

import argparse
import json
import re
import sys

from .box import box_path, find, load_box
from .check import check_box
from .model import LarderError
from .render import recipe_json, recipe_summary, render_list, render_recipe, render_shopping
from .scale import scale_recipe
from .shopping import read_pantry, shopping_list


def cmd_list(args) -> int:
    recipes = load_box(box_path(args.box))
    if args.tag:
        recipes = [r for r in recipes if args.tag.lower() in r.tags]
    return print_listing(recipes, args.json)


def cmd_show(args) -> int:
    recipe = find(load_box(box_path(args.box)), args.slug)
    if args.serves is not None:
        recipe = scale_recipe(recipe, args.serves)
    sys.stdout.write(render_recipe(recipe))
    return 0


def shop_recipe(box, arg: str):
    """`slug` as written, or `slug:N` scaled to N servings."""
    slug, sep, servings = arg.partition(":")
    if not sep:
        return find(box, slug)
    if not re.fullmatch(r"[0-9]+", servings) or int(servings) < 1:
        raise LarderError(f"servings must be a positive whole number: {arg!r}")
    return scale_recipe(find(box, slug), int(servings))


def cmd_shop(args) -> int:
    box = load_box(box_path(args.box))
    recipes = [shop_recipe(box, arg) for arg in args.slugs]
    have = read_pantry(args.have) if args.have else set()
    sys.stdout.write(render_shopping(shopping_list(recipes, have)))
    return 0


def cmd_uses(args) -> int:
    word = args.word.lower()
    recipes = [
        r
        for r in load_box(box_path(args.box))
        if any(word in name.lower() for _amount, _unit, name, _note in r.ingredients)
    ]
    return print_listing(recipes, args.json)


def cmd_export(args) -> int:
    recipe = find(load_box(box_path(args.box)), args.slug)
    print(json.dumps(recipe_json(recipe), indent=2, ensure_ascii=False))
    return 0


def cmd_check(args) -> int:
    count, problems = check_box(box_path(args.box))
    for problem in problems:
        print(problem)
    if problems:
        return 1
    print(f"ok: {count} recipes")
    return 0


def print_listing(recipes, as_json: bool) -> int:
    """Listing commands print one line per recipe, or {"recipes": [...]} with --json."""
    if as_json:
        print(json.dumps({"recipes": [recipe_summary(r) for r in recipes]}, indent=2))
    else:
        sys.stdout.write(render_list(recipes))
    return 0


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--box", metavar="DIR", help="recipe box (default: $LARDER_BOX, ./recipes)")

    parser = argparse.ArgumentParser(prog="larder", description="Recipe box and shopping lists.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("list", parents=[common], help="list recipes")
    p.add_argument("--tag", help="only recipes with this tag")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.set_defaults(run=cmd_list)

    p = sub.add_parser("show", parents=[common], help="print a recipe")
    p.add_argument("slug")
    p.add_argument("--serves", type=int, metavar="N", help="scale to N servings")
    p.set_defaults(run=cmd_show)

    p = sub.add_parser("shop", parents=[common], help="shopping list for recipes")
    p.add_argument("slugs", nargs="+", metavar="SLUG[:N]", help="a recipe, or N servings of it")
    p.add_argument("--have", metavar="FILE", help="ingredients you already have")
    p.set_defaults(run=cmd_shop)

    p = sub.add_parser("uses", parents=[common], help="recipes that use an ingredient")
    p.add_argument("word")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.set_defaults(run=cmd_uses)

    p = sub.add_parser("export", parents=[common], help="print a recipe as JSON")
    p.add_argument("slug")
    p.set_defaults(run=cmd_export)

    p = sub.add_parser("check", parents=[common], help="report problems in recipe files")
    p.set_defaults(run=cmd_check)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.run(args)
    except LarderError as e:
        print(f"larder: {e}", file=sys.stderr)
        return 2
