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
    "oz": (MASS, Fraction("28.349523125")),
    "lb": (MASS, Fraction("453.59237")),
    "fl oz": (VOLUME, Fraction("29.5735295625")),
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
    "ozs": "oz",
    "ounce": "oz",
    "ounces": "oz",
    "lbs": "lb",
    "pound": "lb",
    "pounds": "lb",
    "fl ozs": "fl oz",
    "fl. oz.": "fl oz",
    "fl.oz.": "fl oz",
    "floz": "fl oz",
    "fluid ounce": "fl oz",
    "fluid ounces": "fl oz",
}

# Kitchen measures: `show` prints these as fractions (1 1/2 cup), other units as decimals.
FRACTIONAL = {"tsp", "tbsp", "cup"}


def canonical(word: str) -> str | None:
    """The unit `word` names, or None if it is not a unit."""
    word = word.lower()
    return word if word in UNITS else ALIASES.get(word)


def take_unit(words: list[str]) -> tuple[str | None, int]:
    """Read a unit from the start of `words`: the unit and how many words it used.

    Units can be two words (`fl oz`), so try two words before one.
    """
    for n in (2, 1):
        if len(words) >= n:
            unit = canonical(" ".join(words[:n]))
            if unit is not None:
                return unit, n
    return None, 0


def dimension(unit: str | None) -> str:
    return COUNT if unit is None else UNITS[unit][0]


def to_base(value: Fraction, unit: str | None) -> Fraction:
    """`value` of `unit` in g, ml, or pieces."""
    return value if unit is None else value * UNITS[unit][1]
