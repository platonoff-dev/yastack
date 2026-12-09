import contextlib
import io
import pathlib
import tempfile

from larder.cli import main


def make_box(test, recipes: dict[str, str]) -> pathlib.Path:
    """A temporary recipe box holding `recipes` (slug -> file text), removed after the test."""
    tmp = tempfile.TemporaryDirectory()
    test.addCleanup(tmp.cleanup)
    root = pathlib.Path(tmp.name)
    for slug, text in recipes.items():
        (root / f"{slug}.recipe").write_text(text, encoding="utf-8")
    return root


def run(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


def recipe(title: str, serves: int, *ingredients: str, tags: str = "") -> str:
    head = f"title: {title}\nserves: {serves}\n"
    if tags:
        head += f"tags: {tags}\n"
    body = "".join(f"- {i}\n" for i in ingredients)
    return f"{head}\ningredients:\n{body}\nmethod:\n1. Cook.\n"
