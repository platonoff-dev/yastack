import unittest
from fractions import Fraction

from larder.model import Amount
from larder.quantity import format_amount, format_metric, take_amount
from larder.units import MASS, VOLUME


class TakeAmountTest(unittest.TestCase):
    def test_forms(self):
        cases = {
            "2 eggs": (Amount(Fraction(2)), 1),
            "1.5 kg flour": (Amount(Fraction(3, 2)), 1),
            "1/2 cup milk": (Amount(Fraction(1, 2)), 1),
            "1 1/2 cup milk": (Amount(Fraction(3, 2)), 2),
            "2-3 eggs": (Amount(Fraction(2), Fraction(3)), 1),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(take_amount(text.split()), expected)

    def test_not_an_amount(self):
        for text in ("salt", "a pinch", "1½ cup", "2- eggs", "1/0 cup"):
            with self.subTest(text=text):
                self.assertEqual(take_amount(text.split()), (None, 0))


class FormatTest(unittest.TestCase):
    def test_kitchen_measures_are_quarters(self):
        self.assertEqual(format_amount(Amount(Fraction(9, 4)), "cup"), "2 1/4")
        self.assertEqual(format_amount(Amount(Fraction(1, 10)), "tsp"), "1/4")

    def test_counted_items_are_halves(self):
        self.assertEqual(format_amount(Amount(Fraction(9, 2)), None), "4 1/2")
        self.assertEqual(format_amount(Amount(Fraction(2), Fraction(3)), None), "2-3")

    def test_other_units_are_decimals(self):
        self.assertEqual(format_amount(Amount(Fraction(625, 2)), "g"), "312.5")
        self.assertEqual(format_amount(Amount(Fraction(1, 3)), "kg"), "0.33")

    def test_metric(self):
        self.assertEqual(format_metric(Fraction(450), MASS), "450 g")
        self.assertEqual(format_metric(Fraction(1250), MASS), "1.25 kg")
        self.assertEqual(format_metric(Fraction(1001, 2), VOLUME), "501 ml")
        self.assertEqual(format_metric(Fraction(2000), VOLUME), "2 l")


if __name__ == "__main__":
    unittest.main()
