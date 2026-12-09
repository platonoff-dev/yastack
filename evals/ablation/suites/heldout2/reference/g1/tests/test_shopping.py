import unittest

from tests.helpers import make_box, recipe, run


class ShopTest(unittest.TestCase):
    def shop(self, recipes, *args):
        box = make_box(self, recipes)
        return run("shop", "--box", str(box), *args)

    def test_merges_compatible_units(self):
        code, out, _ = self.shop(
            {
                "a": recipe("A", 2, "0.5 kg flour", "1 cup milk"),
                "b": recipe("B", 2, "800 g flour", "100 ml milk"),
            },
            "a",
            "b",
        )
        self.assertEqual(code, 0)
        self.assertEqual(out, "- 1.3 kg flour\n- 340 ml milk\n")

    def test_mass_and_volume_stay_apart(self):
        _, out, _ = self.shop({"a": recipe("A", 2, "100 g sugar", "2 tbsp sugar")}, "a")
        self.assertEqual(out, "- 100 g sugar\n- 30 ml sugar\n")

    def test_counted_items_round_up_after_summing(self):
        _, out, _ = self.shop(
            {"a": recipe("A", 2, "1/2 lemon"), "b": recipe("B", 2, "1/2 lemon")}, "a", "b"
        )
        self.assertEqual(out, "- 1 lemon\n")

    def test_range_counts_as_upper_end(self):
        _, out, _ = self.shop({"a": recipe("A", 2, "2-3 eggs", "salt, to taste")}, "a")
        self.assertEqual(out, "- 3 eggs\n- salt\n")

    def test_same_recipe_twice(self):
        _, out, _ = self.shop({"a": recipe("A", 2, "200 g rice")}, "a", "a")
        self.assertEqual(out, "- 400 g rice\n")

    def test_have_file(self):
        box = make_box(self, {"a": recipe("A", 2, "200 g rice", "1 onion")})
        pantry = box / "pantry.txt"
        pantry.write_text("# staples\nrice\n\n", encoding="utf-8")
        _, out, _ = run("shop", "--box", str(box), "a", "--have", str(pantry))
        self.assertEqual(out, "- 1 onion\n")

    def test_names_match_ignoring_case_and_spaces(self):
        _, out, _ = self.shop(
            {
                "a": recipe("A", 2, "250 g plain flour", "salt", "1 egg"),
                "b": recipe("B", 2, "0.3 kg Plain  Flour", "Salt, a pinch", "2 Eggs"),
            },
            "a",
            "b",
        )
        self.assertEqual(out, "- 1 egg\n- 2 Eggs\n- 550 g plain flour\n- salt\n")

    def test_have_file_ignores_case_and_spaces(self):
        box = make_box(self, {"a": recipe("A", 2, "200 g Basmati rice", "1 onion", "salt")})
        pantry = box / "pantry.txt"
        pantry.write_text("basmati   RICE\nSALT\n", encoding="utf-8")
        _, out, _ = run("shop", "--box", str(box), "a", "--have", str(pantry))
        self.assertEqual(out, "- 1 onion\n")

    def test_unknown_recipe(self):
        code, out, err = self.shop({"a": recipe("A", 2, "1 egg")}, "a", "nope")
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(err, "larder: no recipe named 'nope'\n")


if __name__ == "__main__":
    unittest.main()
