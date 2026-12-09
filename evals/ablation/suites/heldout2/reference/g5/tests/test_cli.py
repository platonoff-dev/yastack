import json
import unittest

from tests.helpers import make_box, recipe, run

BOX = {
    "soup": recipe("Tomato soup", 4, "1 kg tomatoes", "salt, to taste", tags="Vegan, soup"),
    "toast": recipe("cheese toast", 1, "2 slices bread", "50 g cheese", tags="quick"),
    "bake": recipe("Apple bake", 6, "4 apples", "2 tbsp sugar"),
}


class ListTest(unittest.TestCase):
    def test_sorted_by_title_ignoring_case(self):
        _, out, _ = run("list", "--box", str(make_box(self, BOX)))
        self.assertEqual([line.split()[0] for line in out.splitlines()], ["bake", "toast", "soup"])

    def test_tag_filter_ignores_case(self):
        _, out, _ = run("list", "--box", str(make_box(self, BOX)), "--tag", "VEGAN")
        self.assertEqual(out, "soup  Tomato soup  [vegan, soup]\n")

    def test_json(self):
        _, out, _ = run("list", "--box", str(make_box(self, BOX)), "--json")
        data = json.loads(out)
        self.assertEqual([r["slug"] for r in data["recipes"]], ["bake", "toast", "soup"])

    def test_missing_box(self):
        code, _, err = run("list", "--box", "/nonexistent/box")
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("larder: no recipe box at"))


TAGGED = {**BOX, "salad": recipe("Salad", 2, "1 lettuce", tags="vegan, Quick, VEGAN")}


class TagsTest(unittest.TestCase):
    def test_counts_recipes_per_tag(self):
        _, out, _ = run("tags", "--box", str(make_box(self, TAGGED)))
        self.assertEqual(out, "quick  2\nsoup   1\nvegan  2\n")

    def test_json(self):
        _, out, _ = run("tags", "--box", str(make_box(self, TAGGED)), "--json")
        self.assertEqual(
            json.loads(out),
            {
                "tags": [
                    {"tag": "quick", "recipes": 2},
                    {"tag": "soup", "recipes": 1},
                    {"tag": "vegan", "recipes": 2},
                ]
            },
        )

    def test_missing_box(self):
        code, _, err = run("tags", "--box", "/nonexistent/box")
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("larder: no recipe box at"))


class ShowTest(unittest.TestCase):
    def test_scales(self):
        _, out, _ = run("show", "--box", str(make_box(self, BOX)), "bake", "--serves", "9")
        self.assertIn("- 6 apples\n", out)
        self.assertIn("- 3 tbsp sugar\n", out)

    def test_bad_servings(self):
        code, _, err = run("show", "--box", str(make_box(self, BOX)), "bake", "--serves", "0")
        self.assertEqual(code, 2)
        self.assertIn("positive whole number", err)


class UsesTest(unittest.TestCase):
    def test_substring_ignoring_case(self):
        _, out, _ = run("uses", "--box", str(make_box(self, BOX)), "TOMATO")
        self.assertEqual(out, "soup  Tomato soup  [vegan, soup]\n")


class ExportTest(unittest.TestCase):
    def test_json(self):
        _, out, _ = run("export", "--box", str(make_box(self, BOX)), "soup")
        data = json.loads(out)
        self.assertEqual(data["serves"], 4)
        self.assertEqual(
            data["ingredients"][0],
            {"amount": "1", "unit": "kg", "name": "tomatoes", "note": None},
        )


class CheckTest(unittest.TestCase):
    def test_clean_box(self):
        self.assertEqual(
            run("check", "--box", str(make_box(self, BOX))), (0, "ok: 3 recipes\n", "")
        )

    def test_reports_problems(self):
        box = make_box(
            self,
            {
                "bad": "title: Bad\nserves: lots\n",
                "dup": recipe("Dup", 2, "1 egg", "1 egg"),
            },
        )
        code, out, _ = run("check", "--box", str(box))
        self.assertEqual(code, 1)
        self.assertEqual(
            out,
            "bad.recipe:2: serves must be a positive whole number: 'lots'\n"
            "dup.recipe: 'egg' is listed 2 times\n",
        )


if __name__ == "__main__":
    unittest.main()
