"""Reading and writing amounts: 2, 1.5, 1/2, 1 1/2, 2-3."""

import math
import re
from fractions import Fraction

from .model import Amount
from .units import FRACTIONAL, MASS

_NUMBER = re.compile(r"\d+(?:\.\d+)?|\d+/[1-9]\d*", re.ASCII)


def parse_number(text: str) -> Fraction | None:
    return Fraction(text) if _NUMBER.fullmatch(text) else None


def take_amount(words: list[str]) -> tuple[Amount | None, int]:
    """Read an amount from the start of `words`: the amount and how many words it used."""
    if not words:
        return None, 0
    first = words[0]
    if "-" in first:
        low, _, high = first.partition("-")
        lo, hi = parse_number(low), parse_number(high)
        if lo is None or hi is None:
            return None, 0
        return Amount(lo, hi), 1
    whole = parse_number(first)
    if whole is None:
        return None, 0
    if len(words) > 1 and first.isdigit() and "/" in words[1]:
        part = parse_number(words[1])
        if part is not None:
            return Amount(whole + part), 2
    return Amount(whole), 1


def _round_half_up(x: Fraction) -> int:
    return math.floor(x + Fraction(1, 2))


def fmt_decimal(x: Fraction) -> str:
    """At most two decimals, trailing zeros dropped: 250, 1.5, 0.33."""
    return f"{float(x):.2f}".rstrip("0").rstrip(".")


def fmt_fraction(x: Fraction, step: int) -> str:
    """Nearest 1/step as a mixed number (1/4, 1, 1 1/2), never below 1/step."""
    n = max(1, _round_half_up(x * step))
    whole, rest = divmod(n, step)
    if not rest:
        return str(whole)
    part = Fraction(rest, step)
    part_text = f"{part.numerator}/{part.denominator}"
    return f"{whole} {part_text}" if whole else part_text


def _fmt(x: Fraction, unit: str | None) -> str:
    if unit is None:
        return fmt_fraction(x, 2)
    if unit in FRACTIONAL:
        return fmt_fraction(x, 4)
    return fmt_decimal(x)


def format_amount(amount: Amount, unit: str | None) -> str:
    """An amount in the recipe's own unit, as `show` prints it (without the unit)."""
    text = _fmt(amount.low, unit)
    if amount.high is not None:
        text += "-" + _fmt(amount.high, unit)
    return text


def format_metric(value: Fraction, dim: str) -> str:
    """A shopping-list amount in g or ml: `450 g`, `1.25 kg`, `750 ml`, `2 l`."""
    small, big = ("g", "kg") if dim == MASS else ("ml", "l")
    if value >= 1000:
        return f"{fmt_decimal(value / 1000)} {big}"
    return f"{_round_half_up(value)} {small}"
