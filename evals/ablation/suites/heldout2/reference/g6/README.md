# larder

A recipe box and shopping-list tool for the command line. Python 3.11+, standard library only.

```bash
python3 -m larder list --tag sweet
python3 -m larder show pancakes --serves 6
python3 -m larder shop pancakes tomato-soup --have pantry.txt
```

## Recipe box

A recipe box is a directory of `.recipe` files. A file's name without `.recipe` is the recipe's
slug, which commands use to name it. Every command takes `--box DIR`. Without it, larder uses
`$LARDER_BOX`, then `./recipes`.

## Recipe files

```text
title: Buttermilk pancakes
serves: 4
tags: breakfast, sweet

ingredients:
- 250 g plain flour
- 1 1/2 cup buttermilk
- 2-3 eggs
- salt, to taste

method:
1. Whisk the dry ingredients.
2. Beat in the eggs and buttermilk.
```

- The header is the `key: value` lines at the top of the file, up to the first blank line. The
  keys are `title` (required), `serves` (a positive whole number, default 1), and `tags`
  (comma-separated, case-insensitive). Other keys are allowed and ignored.
- Text between the header and the first section is free text, such as notes or where the recipe
  came from. larder ignores it.
- `ingredients:` and `method:` start the two sections. Each ingredient is a line that starts with
  a dash and a space. Method lines are kept as written.

### Ingredient lines

An ingredient line is `- [amount] [unit] name[, note]`.

- An amount is a whole number (`2`), a decimal (`1.5`), a fraction (`1/2`), a mixed number
  (`1 1/2`), or a range (`2-3`, no spaces, each end a whole number, decimal, or fraction).
- A unit can follow the amount. Without a unit the ingredient is counted (`3 eggs`).
- A line with no amount (`salt, to taste`) is unquantified.
- Everything after the first comma is a note (`chopped`, `to taste`). `show` prints notes. The
  shopping list ignores them.
- Ingredient names match ignoring case and runs of spaces: `Plain  Flour` and `plain flour` are
  the same ingredient.

### Units

| Unit | Also written | Dimension | Size |
| --- | --- | --- | --- |
| `g` | gram, grams | mass | 1 g |
| `kg` | kgs, kilo, kilos, kilogram, kilograms | mass | 1000 g |
| `ml` | millilitre(s), milliliter(s) | volume | 1 ml |
| `l` | litre(s), liter(s) | volume | 1000 ml |
| `tsp` | tsps, teaspoon(s) | volume | 5 ml |
| `tbsp` | tbsps, tablespoon(s) | volume | 15 ml |
| `cup` | cups | volume | 240 ml |
| `oz` | ozs, ounce(s) | mass | 28.35 g |
| `lb` | lbs, pound(s) | mass | 453.59 g |
| `fl oz` | fl ozs, fl. oz., floz, fluid ounce(s) | volume | 29.57 ml |

Units are case-insensitive, and every unit can be written singular or plural, abbreviated or in
full. `oz` is always a mass and `fl oz` a volume. larder never converts between mass and
volume.

## Commands

| Command | What it does |
| --- | --- |
| `list [--tag TAG] [--json]` | List recipes: slug, title, and tags. `--tag` keeps recipes with that tag. |
| `show SLUG [--serves N]` | Print a recipe, scaled to N servings with `--serves`. |
| `shop SLUG [SLUG ...] [--have FILE]` | Print the shopping list for the recipes. |
| `uses WORD [--json]` | List recipes with an ingredient whose name contains WORD, ignoring case. |
| `export SLUG` | Print a recipe as JSON. |
| `check` | Report problems in every recipe file as `file:line: message` or `file: message`. Exits 1 if there are any, else prints `ok: N recipes`. |

## Scaling

`show --serves N` multiplies every amount by N divided by the recipe's `serves`.

- N must be a positive whole number.
- Both ends of a range are scaled.
- Unquantified lines are never scaled.
- `show` keeps each ingredient in the unit the recipe uses. Kitchen measures (`tsp`, `tbsp`,
  `cup`) print as fractions to the nearest quarter (`1 1/2 cup`), never below `1/4`. Counted
  items print to the nearest half (`4 1/2 eggs`). Other units print as decimals with at most two
  places (`312.5 g`).

## Shopping list

`shop` merges the ingredients of every recipe it is given into one list.

- Lines of the same ingredient in compatible units merge into one line. Mass and volume stay on
  separate lines.
- A merged line shows the name as written in the first recipe that lists it.
- Amounts are metric: grams below 1000 g, then kilograms (`1.25 kg`); millilitres below 1000 ml,
  then litres. Grams and millilitres are rounded to whole numbers, kilograms and litres to at
  most two decimals.
- A range counts as its upper end.
- Counted items are summed across all recipes first, then rounded up to a whole number. You
  can't buy half an egg.
- Unquantified ingredients come last, once each.
- Naming a recipe twice shops for it twice.
- `--have FILE` names ingredients you already have, one per line. Blank lines and lines starting
  with `#` are ignored. Those ingredients are left off the list.
- Lines are sorted by name, ignoring case.

## Output conventions

- Listing commands print one line per recipe, sorted alphabetically by title, ignoring case.
- `--json` on a listing command prints one JSON object. Its single key names what is listed
  (`"recipes"`), and its value is a list of objects.
- Errors print `larder: <message>` to standard error and exit with status 2.

## Roadmap

- Shopping for a different number of people: `larder shop pancakes:6 tomato-soup` would buy for
  6 servings of pancakes and the soup as written, following the same rules as `show --serves`.
