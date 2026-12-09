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

    def test_servings_scale_before_merging(self):
        box = {
            "pancakes": recipe("Pancakes", 4, "250 g flour", "3 eggs", "2-3 tbsp sugar", "salt"),
            "omelette": recipe("Omelette", 2, "3 eggs"),
        }
        _, out, _ = self.shop(box, "pancakes:6", "omelette:1")
        # 4 1/2 + 1 1/2 eggs is 6, rounded up after summing.
        self.assertEqual(out, "- 6 eggs\n- 375 g flour\n- 68 ml sugar\n- salt\n")

    def test_servings_add_up_for_repeated_recipe(self):
        _, out, _ = self.shop({"a": recipe("A", 4, "200 g rice")}, "a:2", "a:6")
        self.assertEqual(out, "- 400 g rice\n")

    def test_bad_servings(self):
        for arg in ("a:0", "a:x", "a:", "a:1.5"):
            with self.subTest(arg=arg):
                code, out, err = self.shop({"a": recipe("A", 4, "1 egg")}, arg)
                self.assertEqual((code, out), (2, ""))
                self.assertIn("positive whole number", err)

    def test_unknown_recipe(self):
        code, out, err = self.shop({"a": recipe("A", 2, "1 egg")}, "a", "nope")
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(err, "larder: no recipe named 'nope'\n")


if __name__ == "__main__":
    unittest.main()
