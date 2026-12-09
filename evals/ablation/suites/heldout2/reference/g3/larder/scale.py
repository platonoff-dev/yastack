"""Scaling a recipe to a different number of servings."""

import dataclasses
from fractions import Fraction

from .model import LarderError, Recipe


def scale_recipe(recipe: Recipe, servings: int) -> Recipe:
    """`recipe` for `servings` people. Unquantified lines are never scaled."""
    if servings < 1:
        raise LarderError("servings must be a positive whole number")
    factor = Fraction(servings, recipe.serves)
    ingredients = [
        i if i.amount is None else dataclasses.replace(i, amount=i.amount.scaled(factor))
        for i in recipe.ingredients
    ]
    return dataclasses.replace(recipe, serves=servings, ingredients=ingredients)
