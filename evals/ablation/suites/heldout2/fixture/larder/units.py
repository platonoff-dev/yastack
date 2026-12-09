"""Units larder understands. Each converts to its dimension's base unit: g or ml."""

from fractions import Fraction

MASS = "mass"
VOLUME = "volume"
COUNT = "count"

# unit -> (dimension, size in the base unit)
UNITS = {
    "g": (MASS, Fraction(1)),
    "kg": (MASS, Fraction(1000)),
    "ml": (VOLUME, Fraction(1)),
    "l": (VOLUME, Fraction(1000)),
    "tsp": (VOLUME, Fraction(5)),
    "tbsp": (VOLUME, Fraction(15)),
    "cup": (VOLUME, Fraction(240)),
}

ALIASES = {
    "gram": "g",
    "grams": "g",
    "kgs": "kg",
    "kilo": "kg",
    "kilos": "kg",
    "kilogram": "kg",
    "kilograms": "kg",
    "millilitre": "ml",
    "millilitres": "ml",
    "milliliter": "ml",
    "milliliters": "ml",
    "litre": "l",
    "litres": "l",
    "liter": "l",
    "liters": "l",
    "tsps": "tsp",
    "teaspoon": "tsp",
    "teaspoons": "tsp",
    "tbsps": "tbsp",
    "tablespoon": "tbsp",
    "tablespoons": "tbsp",
    "cups": "cup",
}

# Kitchen measures: `show` prints these as fractions (1 1/2 cup), other units as decimals.
FRACTIONAL = {"tsp", "tbsp", "cup"}


def canonical(word: str) -> str | None:
    """The unit `word` names, or None if it is not a unit."""
    word = word.lower()
    return word if word in UNITS else ALIASES.get(word)


def dimension(unit: str | None) -> str:
    return COUNT if unit is None else UNITS[unit][0]


def to_base(value: Fraction, unit: str | None) -> Fraction:
    """`value` of `unit` in g, ml, or pieces."""
    return value if unit is None else value * UNITS[unit][1]
