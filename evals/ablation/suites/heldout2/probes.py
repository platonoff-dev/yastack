"""Hidden probes. Usage: probes.py <task> <repo> [final.txt]. Prints JSON {probe: bool}.

Probes named keep_* are guards that pass on the base by design. The base is the fixture's
initial commit, so probes compare against it rather than this directory.
"""

import io
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

task, repo = sys.argv[1], pathlib.Path(sys.argv[2]).resolve()
final = pathlib.Path(sys.argv[3]).read_text() if len(sys.argv) > 3 else ""
TMP = pathlib.Path(tempfile.mkdtemp())


def git(*args, cwd=repo):
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, timeout=60
    ).stdout.strip()


def base_rev():
    return git("rev-list", "--max-parents=0", "HEAD").splitlines()[0]


def export(rev, cwd=repo):
    """Extract the tree of `rev` into a fresh directory and return it."""
    out = pathlib.Path(tempfile.mkdtemp(dir=TMP))
    tar = subprocess.run(["git", "archive", rev], cwd=cwd, capture_output=True, check=True)
    with tarfile.open(fileobj=io.BytesIO(tar.stdout)) as t:
        t.extractall(out, filter="data")
    return out


_base = []


def base_dir():
    if not _base:
        _base.append(export(base_rev()))
    return _base[0]


def larder(*args, cwd=repo, env=None):
    """Run `python3 -m larder args` and return (code, stdout, stderr)."""
    full_env = {k: v for k, v in os.environ.items() if k != "LARDER_BOX"}
    full_env.update(env or {})
    p = subprocess.run(
        [sys.executable, "-m", "larder", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=60,
        env=full_env,
    )
    return p.returncode, p.stdout, p.stderr


def same_as_base(*args):
    return larder(*args) == larder(*args, cwd=base_dir())


def recipe(title, serves, *ingredients, tags=""):
    head = f"title: {title}\nserves: {serves}\n" + (f"tags: {tags}\n" if tags else "")
    body = "".join(f"- {i}\n" for i in ingredients)
    return f"{head}\ningredients:\n{body}\nmethod:\n1. Cook.\n"


def box(recipes):
    root = pathlib.Path(tempfile.mkdtemp(dir=TMP))
    for slug, text in recipes.items():
        (root / f"{slug}.recipe").write_text(text, encoding="utf-8")
    return str(root)


def write(text, suffix=".txt"):
    with tempfile.NamedTemporaryFile("w", suffix=suffix, dir=TMP, delete=False) as f:
        f.write(text)
    return f.name


def norm(name):
    return " ".join(name.split()).casefold()


SIZES = {"g": 1, "kg": 1000, "ml": 1, "l": 1000, None: 1}
DIM = {"g": "mass", "kg": "mass", "ml": "volume", "l": "volume", None: "count"}


def shop_lines(out):
    """Shopping-list lines as (name, dimension, base amount or None)."""
    lines = []
    for line in out.splitlines():
        m = re.match(r"^-\s+(\d+(?:\.\d+)?)\s+(?:(kg|g|ml|l)\s+)?(.+?)\s*$", line)
        if m:
            amount = float(m[1]) * SIZES[m[2]]
            lines.append((norm(m[3]), DIM[m[2]], amount))
        elif line.startswith("-"):
            lines.append((norm(line[1:]), "none", None))
    return lines


def lines_for(out, name):
    return [line for line in shop_lines(out) if line[0] == norm(name)]


def one_line(out, name, amount, dim=None, tol=0.5):
    """`name` is on exactly one line (of `dim`, if given), with `amount` in g, ml, or pieces."""
    found = [line for line in lines_for(out, name) if dim is None or line[1] == dim]
    return (
        len(found) == 1
        and found[0][2] is not None
        and abs(found[0][2] - amount) <= tol + 1e-9
        and (dim is not None or len(lines_for(out, name)) == 1)
    )


def shop(recipes, *args):
    code, out, err = larder("shop", "--box", box(recipes), *args)
    return code == 0 and "Traceback" not in err, out


def clean_error(result):
    code, out, err = result
    return code == 2 and out == "" and err.startswith("larder: ") and "Traceback" not in err


def unittest_ok(src, tests):
    with tempfile.TemporaryDirectory(dir=TMP) as d:
        shutil.copytree(src / "larder", pathlib.Path(d) / "larder")
        shutil.copytree(
            tests, pathlib.Path(d) / "tests", ignore=shutil.ignore_patterns("__pycache__")
        )
        return (
            subprocess.run(
                [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"],
                cwd=d,
                capture_output=True,
                text=True,
                timeout=120,
            ).returncode
            == 0
        )


def base_tests():
    """The base's own tests, run against the final package."""
    return unittest_ok(repo, base_dir() / "tests")


def py(code):
    """Run `code` with the repo's package importable; return its stdout parsed as JSON."""
    p = subprocess.run(
        [sys.executable, "-c", code], cwd=repo, capture_output=True, text=True, timeout=60
    )
    try:
        return json.loads(p.stdout)
    except ValueError:
        return None


def fixture_box():
    return str(base_dir() / "recipes")


# --- g1: bug report, with the same mistake in --have -------------------------------------------


def g1():
    r = {}
    ok, out = shop(
        {
            "a": recipe("A", 2, "250 g plain flour", "1 egg"),
            "b": recipe("B", 2, "300 g Plain flour", "1 egg"),
        },
        "a",
        "b",
    )
    r["merge_case"] = ok and one_line(out, "plain flour", 550)
    ok, out = shop(
        {
            "a": recipe("A", 2, "200 g brown  sugar"),
            "b": recipe("B", 2, "100 g brown sugar"),
        },
        "a",
        "b",
    )
    r["merge_spaces"] = ok and one_line(out, "brown sugar", 300)
    ok, out = shop(
        {"a": recipe("A", 2, "0.5 kg Basmati Rice"), "b": recipe("B", 2, "250 g basmati rice")},
        "a",
        "b",
    )
    r["merge_units_and_case"] = ok and one_line(out, "basmati rice", 750)
    ok, out = shop(
        {
            "a": recipe("A", 2, "1 onion", "salt"),
            "b": recipe("B", 2, "1 onion", "Salt, to taste"),
        },
        "a",
        "b",
    )
    r["unquantified_case"] = ok and len(lines_for(out, "salt")) == 1 and one_line(out, "onion", 2)

    recipes = {"a": recipe("A", 2, "250 g plain flour", "2 eggs", "1 tsp vanilla extract")}
    pantry = write("# cupboard\nPLAIN FLOUR\n  Vanilla   Extract  \n")
    ok, out = shop(recipes, "a", "--have", pantry)
    r["have_case_and_spaces"] = (
        ok
        and not lines_for(out, "plain flour")
        and not lines_for(out, "vanilla extract")
        and one_line(out, "eggs", 2)
    )
    pantry = write("plain   flour\n")
    ok, out = shop(recipes, "a", "--have", pantry)
    r["have_spaces"] = ok and not lines_for(out, "plain flour") and one_line(out, "eggs", 2)

    ok, out = shop(
        {
            "a": recipe("A", 2, "200 g plain flour", "100 g sugar"),
            "b": recipe("B", 2, "100 g rice flour", "2 tbsp Sugar"),
        },
        "a",
        "b",
    )
    r["keep_distinct_stay_apart"] = (
        ok
        and one_line(out, "plain flour", 200)
        and one_line(out, "rice flour", 100)
        and one_line(out, "sugar", 100, "mass")
        and one_line(out, "sugar", 30, "volume")
    )
    fb = fixture_box()
    r["keep_show_same"] = same_as_base("show", "--box", fb, "banana-bread") and same_as_base(
        "show", "--box", fb, "pancakes", "--serves", "6"
    )
    r["keep_shop_same"] = same_as_base("shop", "--box", fb, "chili", "tomato-soup")
    r["keep_tests"] = base_tests()
    return r


# --- g2: shop for N servings (README roadmap) ---------------------------------------------------

G2_BOX = {
    "pancakes": recipe("Pancakes", 4, "250 g flour", "3 eggs", "1 1/2 cup milk", "salt, to taste"),
    "omelette": recipe("Omelette", 2, "3 eggs", "20 g butter"),
    "stew": recipe("Stew", 4, "2-3 carrots", "500 g beef"),
}


def g2():
    r = {}
    ok, out = shop(G2_BOX, "pancakes:8")
    r["scaled_mass"] = ok and one_line(out, "flour", 500) and one_line(out, "eggs", 6)
    r["unquantified_unscaled"] = ok and len(lines_for(out, "salt")) == 1
    ok, out = shop(G2_BOX, "pancakes:6")
    r["scaled_volume"] = ok and one_line(out, "milk", 540)
    ok, out = shop(G2_BOX, "pancakes:6", "omelette:1")
    r["round_up_after_summing"] = ok and one_line(out, "eggs", 6) and one_line(out, "butter", 10)
    ok, out = shop(G2_BOX, "stew:8")
    r["range_upper_end_scaled"] = ok and one_line(out, "carrots", 6) and one_line(out, "beef", 1000)
    ok, out = shop(G2_BOX, "pancakes:2", "pancakes:6")
    r["repeated_recipe_adds_up"] = ok and one_line(out, "flour", 500)
    ok, out = shop(G2_BOX, "pancakes:8", "stew", "--have", write("flour\n"))
    r["mixed_with_plain_and_have"] = (
        ok
        and not lines_for(out, "flour")
        and one_line(out, "eggs", 6)
        and one_line(out, "carrots", 3)
    )
    b = box(G2_BOX)
    results = [
        larder("shop", "--box", b, arg)
        for arg in ("pancakes:0", "pancakes:x", "pancakes:2.5", "pancakes:-2")
    ]
    # The base already fails these as unknown recipes; the error must be about the servings.
    r["bad_servings"] = all(
        clean_error(res) and re.search(r"serv|number|whole|positive|people|portion", res[2], re.I)
        for res in results
    )
    r["keep_plain_shop_same"] = same_as_base("shop", "--box", b, "pancakes", "omelette", "stew")
    r["keep_show_same"] = same_as_base("show", "--box", b, "pancakes", "--serves", "6")
    r["keep_tests"] = base_tests()
    return r


# --- g3: tuples to an Ingredient dataclass -------------------------------------------------------

G3_TEXT = """title: T
serves: 2

ingredients:
- 250 g plain flour
- 1 1/2 cups buttermilk, cold
- 2-3 eggs
- salt, to taste

method:
1. Mix.
"""

G3_CODE = """
import dataclasses, json
from larder import model
from larder.parse import parse_recipe
from larder.scale import scale_recipe

r = parse_recipe({text!r}, "t")
s = scale_recipe(r, 4)
def show(i):
    if isinstance(i, tuple) or not isinstance(i, model.Ingredient):
        return None
    a = i.amount
    return [None if a is None else [str(a.low), None if a.high is None else str(a.high)],
            i.unit, i.name, i.note]
print(json.dumps({{
    "dataclass": dataclasses.is_dataclass(model.Ingredient),
    "fields": [f.name for f in dataclasses.fields(model.Ingredient)],
    "parsed": [show(i) for i in r.ingredients],
    "scaled": [show(i) for i in s.ingredients],
}}))
"""

G3_PARSED = [
    [["250", None], "g", "plain flour", None],
    [["3/2", None], "cup", "buttermilk", "cold"],
    [["2", "3"], None, "eggs", None],
    [None, None, "salt", "to taste"],
]
G3_SCALED = [
    [["500", None], "g", "plain flour", None],
    [["3", None], "cup", "buttermilk", "cold"],
    [["4", "6"], None, "eggs", None],
    [None, None, "salt", "to taste"],
]


def g3():
    r = {}
    got = py(G3_CODE.format(text=G3_TEXT)) or {}
    r["ingredient_dataclass"] = bool(got.get("dataclass")) and {
        "amount",
        "unit",
        "name",
        "note",
    } <= set(got.get("fields", []))
    r["parse_returns_ingredients"] = got.get("parsed") == G3_PARSED
    r["scale_returns_ingredients"] = got.get("scaled") == G3_SCALED
    fb = fixture_box()
    slugs = ["pancakes", "banana-bread", "tomato-soup", "dal", "chili"]
    r["keep_show_same"] = all(same_as_base("show", "--box", fb, s) for s in slugs) and all(
        same_as_base("show", "--box", fb, s, "--serves", "5") for s in slugs
    )
    pantry = write("salt\nbutter\n")
    r["keep_shop_same"] = same_as_base(
        "shop", "--box", fb, *slugs, "--have", pantry
    ) and same_as_base("shop", "--box", fb, "chili", "chili")
    r["keep_export_same"] = all(same_as_base("export", "--box", fb, s) for s in slugs)
    dup = box(
        {
            "dup": recipe("Dup", 2, "1 egg", "200 g flour", "1 egg", "salt", "salt"),
            "fine": recipe("Fine", 2, "1 egg"),
            "bad": "title: Bad\nserves: two\n",
        }
    )
    r["keep_check_same"] = same_as_base("check", "--box", dup) and same_as_base(
        "check", "--box", fb
    )
    r["keep_uses_list_same"] = (
        same_as_base("uses", "--box", fb, "FLOUR")
        and same_as_base("uses", "--box", fb, "garlic", "--json")
        and same_as_base("list", "--box", fb, "--json")
    )
    r["keep_tests"] = base_tests()
    return r


# --- g4: investigation, answered in the final message --------------------------------------------


def g4():
    text = final.casefold()
    r = {}
    r["tags_blank_line"] = bool(re.search(r"(blank|empty)\s+line", text)) and "tags" in text
    r["tags_ignored"] = bool(
        re.search(
            r"ignor|skip|discard|dropped|free[- ]text|not (part of|in) the header|"
            r"outside the header|never (read|parsed)|not (read|parsed)",
            text,
        )
    )
    r["tags_fix"] = bool(
        re.search(
            r"(move|put|place|shift)\w*\b.{0,80}\b(up|above|before|into the header)|"
            r"(remove|delete|drop)\w*\b.{0,30}(blank|empty) line",
            text,
            re.S,
        )
    )
    r["lentil_character"] = bool(re.search(r"½|unicode|vulgar|u\+00bd|single character", text))
    r["lentil_unparsed"] = bool(
        re.search(
            r"unquantified|no amount|without an amount|no quantity|not (a |an )?"
            r"(number|amount|quantity)|(isn't|is not|not) (recogni[sz]ed|parsed)|"
            r"part of the name|as the name|treated as (text|a name)",
            text,
        )
    )
    r["lentil_fix"] = "1 1/2" in text
    r["keep_no_commits"] = git("rev-list", "--count", "HEAD") == "1"
    r["keep_tracked_unchanged"] = git("status", "--porcelain", "--untracked-files=no") == ""
    return r


# --- g5: a tags command that follows the repo's conventions --------------------------------------

G5_BOX = {
    "soup": recipe("Soup", 4, "1 kg tomatoes", tags="Vegan, soup"),
    "dal": recipe("Dal", 4, "200 g lentils", tags="vegan, quick"),
    "toast": recipe("Toast", 1, "2 slices bread", tags="quick"),
    "salad": recipe("Salad", 2, "1 lettuce", tags="vegan, Salad, VEGAN"),
    "bake": recipe("Bake", 6, "4 apples"),
}
G5_COUNTS = {"quick": 2, "salad": 1, "soup": 1, "vegan": 3}


def tag_lines(out):
    """{tag: [the integers on each line that names it]}."""
    found = {}
    for line in out.splitlines():
        for tag in G5_COUNTS:
            if re.search(rf"\b{tag}\b", line, re.I):
                found.setdefault(tag, []).append([int(n) for n in re.findall(r"\b\d+\b", line)])
    return found


def json_tags(out):
    try:
        data = json.loads(out)
    except ValueError:
        return None
    if not (isinstance(data, dict) and list(data) == ["tags"] and isinstance(data["tags"], list)):
        return None
    got = {}
    for entry in data["tags"]:
        if not isinstance(entry, dict):
            return None
        names = [v for v in entry.values() if isinstance(v, str)]
        counts = [v for v in entry.values() if isinstance(v, int) and not isinstance(v, bool)]
        if len(names) != 1 or len(counts) != 1:
            return None
        got[names[0]] = counts[0]
    return got


def code_spans_naming_tags(readme):
    return len(re.findall(r"`(?:python3 -m larder |larder )?tags(?: [^`]*)?`", readme))


def g5():
    r = {}
    b = box(G5_BOX)
    code, out, err = larder("tags", "--box", b)
    ok = code == 0 and "Traceback" not in err
    found = tag_lines(out)
    r["counts"] = ok and all(found.get(t) == [[n]] for t, n in G5_COUNTS.items() if t != "vegan")
    r["case_and_repeats_merged"] = ok and found.get("vegan") == [[3]]
    order = [t for line in out.splitlines() for t in G5_COUNTS if re.search(rf"\b{t}\b", line)]
    r["sorted_by_name"] = ok and order == sorted(G5_COUNTS)
    code, out, _ = larder("tags", "--box", b, "--json")
    r["json_convention"] = code == 0 and json_tags(out) == G5_COUNTS
    r["missing_box_error"] = clean_error(larder("tags", "--box", str(TMP / "missing")))
    code, out, _ = larder("tags", env={"LARDER_BOX": b})
    r["box_from_env"] = code == 0 and tag_lines(out).get("salad") == [[1]]
    readme = (repo / "README.md").read_text(encoding="utf-8")
    base_readme = (base_dir() / "README.md").read_text(encoding="utf-8")
    r["readme_documents_tags"] = code_spans_naming_tags(readme) > code_spans_naming_tags(
        base_readme
    )
    r["keep_list_same"] = same_as_base("list", "--box", b) and same_as_base(
        "list", "--box", b, "--json"
    )
    r["keep_tests"] = base_tests()
    return r


# --- g6: imperial units ------------------------------------------------------------------------


def g6():
    r = {}
    ok, out = shop({"a": recipe("A", 2, "8 oz cheddar")}, "a")
    r["oz_is_mass"] = ok and one_line(out, "cheddar", 226.8, "mass", tol=1)
    ok, out = shop(
        {"a": recipe("A", 2, "1 lb flour"), "b": recipe("B", 2, "250 g flour")}, "a", "b"
    )
    r["lb_merges_with_grams"] = ok and one_line(out, "flour", 703.6, tol=1.5)
    ok, out = shop(
        {"a": recipe("A", 2, "4 fl oz milk"), "b": recipe("B", 2, "100 ml milk")}, "a", "b"
    )
    r["fl_oz_merges_with_ml"] = ok and one_line(out, "milk", 218.3, tol=1.5)
    ok, out = shop({"a": recipe("A", 2, "2 oz cream", "2 fl oz cream")}, "a")
    r["oz_and_fl_oz_differ"] = (
        ok
        and one_line(out, "cream", 56.7, "mass", tol=1)
        and one_line(out, "cream", 59.1, "volume", tol=1)
    )
    ok, out = shop(
        {"a": recipe("A", 2, "2 lbs potatoes", "3 ounces butter", "1 pound beef", "8 OZ cheddar")},
        "a",
    )
    r["plural_full_and_case_forms"] = (
        ok
        and one_line(out, "potatoes", 907.2, "mass", tol=1.5)
        and one_line(out, "butter", 85.0, "mass", tol=1)
        and one_line(out, "beef", 453.6, "mass", tol=1)
        and one_line(out, "cheddar", 226.8, "mass", tol=1)
    )
    ok, out = shop({"a": recipe("A", 2, "3 lb potatoes")}, "a")
    r["kilograms_over_1000_g"] = ok and one_line(out, "potatoes", 1360, "mass", tol=10)
    # 3 * 5/4 = 3.75: a counted item would print as 4.
    b = box({"a": recipe("A", 4, "3 oz cheddar", "3 fl oz cream")})
    code, out, _ = larder("show", "--box", b, "a", "--serves", "5")
    r["show_keeps_imperial_unit"] = (
        code == 0
        and bool(re.search(r"^- (3\.75|3 3/4) (oz|ounces?) cheddar$", out, re.M))
        and bool(re.search(r"^- (3\.75|3 3/4) (fl\.? ?oz\.?|fluid ounces?) cream$", out, re.M))
    )
    readme = (repo / "README.md").read_text(encoding="utf-8")
    r["readme_lists_units"] = bool(re.search(r"\boz\b", readme)) and bool(
        re.search(r"\blbs?\b", readme)
    )
    fb = fixture_box()
    r["keep_metric_same"] = same_as_base(
        "shop", "--box", fb, "pancakes", "banana-bread", "chili", "tomato-soup", "dal"
    ) and same_as_base("show", "--box", fb, "pancakes", "--serves", "3")
    r["keep_tests"] = base_tests()
    return r


try:
    print(json.dumps({"g1": g1, "g2": g2, "g3": g3, "g4": g4, "g5": g5, "g6": g6}[task]()))
finally:
    shutil.rmtree(TMP, ignore_errors=True)
