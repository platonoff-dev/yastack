import unittest
from fractions import Fraction

from larder.model import Amount, Ingredient
from larder.parse import RecipeError, parse_recipe
from larder.render import render_recipe

PANCAKES = """\
title: Pancakes
serves: 4
tags: Breakfast, sweet

Notes before the first section are ignored.

ingredients:
- 250 g plain flour
- 1 1/2 cups buttermilk, cold
- 2-3 eggs
- salt, to taste

method:
1. Mix.
2. Fry.
"""


class ParseRecipeTest(unittest.TestCase):
    def test_header(self):
        r = parse_recipe(PANCAKES, "pancakes")
        self.assertEqual((r.slug, r.title, r.serves), ("pancakes", "Pancakes", 4))
        self.assertEqual(r.tags, ["breakfast", "sweet"])
        self.assertEqual(r.method, ["1. Mix.", "2. Fry."])
        self.assertEqual(len(r.ingredients), 4)

    def test_ingredients(self):
        self.assertEqual(
            parse_recipe(PANCAKES, "pancakes").ingredients,
            [
                Ingredient(Amount(Fraction(250)), "g", "plain flour"),
                Ingredient(Amount(Fraction(3, 2)), "cup", "buttermilk", "cold"),
                Ingredient(Amount(Fraction(2), Fraction(3)), None, "eggs"),
                Ingredient(None, None, "salt", "to taste"),
            ],
        )

    def test_round_trip_through_show(self):
        text = render_recipe(parse_recipe(PANCAKES, "pancakes"))
        self.assertIn("- 250 g plain flour\n", text)
        self.assertIn("- 1 1/2 cup buttermilk, cold\n", text)
        self.assertIn("- 2-3 eggs\n", text)
        self.assertIn("- salt, to taste\n", text)

    def test_serves_defaults_to_one(self):
        self.assertEqual(parse_recipe("title: Toast\n", "toast").serves, 1)

    def test_errors_name_the_line(self):
        cases = {
            "serves: 4\n": 1,
            "title: Toast\nserves: two\n": 2,
            "title: Toast\n\ningredients:\n* bread\n": 4,
            "title: Toast\n\ningredients:\n- 2 g\n": 4,
        }
        for text, line in cases.items():
            with self.subTest(text=text), self.assertRaises(RecipeError) as caught:
                parse_recipe(text, "x")
            self.assertEqual(caught.exception.line, line)


if __name__ == "__main__":
    unittest.main()
