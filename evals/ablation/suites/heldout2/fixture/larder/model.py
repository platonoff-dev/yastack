"""Recipe data and the error every user-facing failure raises."""

from dataclasses import dataclass, field
from fractions import Fraction


class LarderError(Exception):
    """A problem to report to the user as `larder: <message>`."""


@dataclass(frozen=True)
class Amount:
    """A quantity, or a range of quantities when `high` is set."""

    low: Fraction
    high: Fraction | None = None

    def scaled(self, factor: Fraction) -> "Amount":
        return Amount(self.low * factor, None if self.high is None else self.high * factor)

    @property
    def upper(self) -> Fraction:
        return self.low if self.high is None else self.high


# An ingredient is a tuple (amount, unit, name, note):
#   amount  Amount, or None for an unquantified line ("salt, to taste")
#   unit    a canonical unit from units.UNITS, or None for counted and unquantified items
#   name    the name as written in the recipe
#   note    the text after the first comma, or None


@dataclass
class Recipe:
    slug: str
    title: str
    serves: int
    tags: list[str] = field(default_factory=list)
    ingredients: list[tuple] = field(default_factory=list)
    method: list[str] = field(default_factory=list)
