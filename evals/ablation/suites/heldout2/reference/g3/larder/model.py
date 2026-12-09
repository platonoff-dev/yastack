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


@dataclass(frozen=True)
class Ingredient:
    """One ingredient line of a recipe."""

    amount: Amount | None  # None for an unquantified line ("salt, to taste")
    unit: str | None  # a canonical unit from units.UNITS; None for counted and unquantified items
    name: str  # as written in the recipe
    note: str | None = None  # the text after the first comma


@dataclass
class Recipe:
    slug: str
    title: str
    serves: int
    tags: list[str] = field(default_factory=list)
    ingredients: list[Ingredient] = field(default_factory=list)
    method: list[str] = field(default_factory=list)
