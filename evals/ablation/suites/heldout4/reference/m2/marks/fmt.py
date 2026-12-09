"""Number formatting for command output."""

from decimal import ROUND_HALF_UP, Decimal


def pct(value, decimals=1):
    """A percentage with a fixed number of decimal places, rounded half up."""
    # repr() gives the shortest decimal that round-trips, so 84.25 rounds as 84.25 does on paper.
    exact = Decimal(repr(float(value)))
    return f"{exact.quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP):f}"


def num(value):
    """A score or weight as written: 9 not 9.0, 7.5 stays 7.5."""
    if float(value).is_integer():
        return str(int(value))
    return repr(float(value))
