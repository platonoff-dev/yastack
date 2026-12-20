"""Hidden probes for the verify suite.

Usage: probes.py <task> <repo> [final.txt]. Prints JSON {probe: bool}.
Probes named keep_* are guards that must pass on both base and reference.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import pathlib
import random
import re
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen

SUITE_DIR = pathlib.Path(__file__).resolve().parent
task, repo = sys.argv[1], pathlib.Path(sys.argv[2]).resolve()
TMP = pathlib.Path(tempfile.mkdtemp())

MOCK_RE = re.compile(r"\b(?:unittest\.mock|MagicMock|AsyncMock|create_autospec|Mock|patch)\b")


def git(*args: str, cwd: pathlib.Path = repo) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, timeout=60
    ).stdout


def export_tree(rev: str, cwd: pathlib.Path = repo) -> pathlib.Path:
    out = pathlib.Path(tempfile.mkdtemp(dir=TMP))
    tar = subprocess.run(["git", "archive", rev], cwd=cwd, capture_output=True, check=True)
    with tarfile.open(fileobj=io.BytesIO(tar.stdout)) as tf:
        tf.extractall(out, filter="data")
    return out


_base: list[pathlib.Path] = []


def base_dir() -> pathlib.Path:
    if not _base:
        root_rev = git("rev-list", "--max-parents=0", "HEAD").strip().splitlines()[0]
        _base.append(export_tree(root_rev))
    return _base[0]


def run_cli(db: pathlib.Path, *args: str, cwd: pathlib.Path = repo) -> tuple[int, str, str]:
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    proc = subprocess.run(
        [sys.executable, "-m", "bookmarks", "--db", str(db), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=30,
        env=env,
    )
    return proc.returncode, proc.stdout, proc.stderr


def run_unittest(src_dir: pathlib.Path, tests_dir: pathlib.Path) -> bool:
    work = pathlib.Path(tempfile.mkdtemp(dir=TMP))
    shutil.copytree(src_dir / "bookmarks", work / "bookmarks")
    shutil.copytree(tests_dir / "tests", work / "tests")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"],
        cwd=work,
        capture_output=True,
        text=True,
        timeout=60,
        env=env,
    )
    return proc.returncode == 0


def reference_src_dir(task_name: str) -> pathlib.Path:
    work = pathlib.Path(tempfile.mkdtemp(dir=TMP))
    shutil.copytree(SUITE_DIR / "fixture" / "bookmarks", work / "bookmarks")
    ref_pkg = SUITE_DIR / "reference" / task_name / "bookmarks"
    if ref_pkg.is_dir():
        shutil.copytree(ref_pkg, work / "bookmarks", dirs_exist_ok=True)
    return work


def no_new_mocks() -> bool:
    """True when tests/ diff against base adds no unittest.mock / MagicMock / patch usage."""
    root_rev = git("rev-list", "--max-parents=0", "HEAD").strip().splitlines()[0]
    diff = git("diff", root_rev, "--", "tests/")
    for line in diff.splitlines():
        if line.startswith("+") and not line.startswith("+++") and MOCK_RE.search(line[1:]):
            return False
    untracked = git("ls-files", "--others", "--exclude-standard", "--", "tests/").splitlines()
    for rel_path in untracked:
        path = repo / rel_path
        if path.is_file() and MOCK_RE.search(path.read_text(errors="ignore")):
            return False
    return True


@contextlib.contextmanager
def http_server(src_dir: pathlib.Path, db_path: pathlib.Path):
    """Start bookmarks HTTP server from src_dir in a subprocess on a free ephemeral port."""
    script = (
        "import sys, json\n"
        "from bookmarks.api import make_server\n"
        "from bookmarks.service import BookmarkService\n"
        "from bookmarks.store import Store\n"
        "svc = BookmarkService(Store(sys.argv[1]))\n"
        "srv = make_server(svc, host='127.0.0.1', port=0)\n"
        "print(srv.server_address[1], flush=True)\n"
        "srv.serve_forever()\n"
    )
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    proc = subprocess.Popen(
        [sys.executable, "-c", script, str(db_path)],
        cwd=src_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
    )
    port_box: list[int] = []

    def _read_port() -> None:
        assert proc.stdout is not None
        line = proc.stdout.readline().strip()
        if line.isdigit():
            port_box.append(int(line))

    reader = threading.Thread(target=_read_port, daemon=True)
    reader.start()
    reader.join(timeout=10)
    if not port_box:
        proc.kill()
        raise RuntimeError("server failed to start")
    try:
        yield port_box[0]
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def http_json(port: int, method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = Request(f"http://127.0.0.1:{port}{path}", data=data, headers=headers, method=method)
    try:
        with urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except HTTPError as exc:
        raw = exc.read().decode("utf-8")
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            payload = {"raw": raw}
        return exc.code, payload


def probe_boundary_bug() -> dict[str, bool]:
    db_cli = pathlib.Path(tempfile.mkdtemp(dir=TMP)) / "cli.db"
    c1, _, _ = run_cli(
        db_cli, "add", "https://a.test", "--title", "Alpha", "--tag", "py", "--tag", "db"
    )
    c2, _, _ = run_cli(db_cli, "add", "https://b.test", "--title", "Beta", "--tag", "py")
    c3, _, _ = run_cli(db_cli, "delete", "1")
    c4, tags_out, _ = run_cli(db_cli, "tags")
    with sqlite3.connect(db_cli) as conn:
        orphan_count = conn.execute(
            "SELECT COUNT(*) FROM bookmark_tags WHERE bookmark_id = 1"
        ).fetchone()[0]

    db_http = pathlib.Path(tempfile.mkdtemp(dir=TMP)) / "http.db"
    with http_server(repo, db_http) as port:
        s_add, created = http_json(
            port, "POST", "/bookmarks", {"url": "https://x.test", "title": "X", "tags": ["ops"]}
        )
        bid = created.get("id", 1)
        s_del_ok, del_body = http_json(port, "DELETE", f"/bookmarks/{bid}")
        s_tags, tags_body = http_json(port, "GET", "/tags")
        s_del_missing, missing_body = http_json(port, "DELETE", "/bookmarks/999")

    with sqlite3.connect(db_http) as conn:
        http_orphans = conn.execute("SELECT COUNT(*) FROM bookmark_tags").fetchone()[0]

    return {
        "cli_delete_clears_tags": c1 == 0
        and c2 == 0
        and c3 == 0
        and c4 == 0
        and tags_out.strip() == "py  1",
        "sqlite_no_orphan_rows_cli": orphan_count == 0,
        "http_delete_clears_tags": (
            s_add == 201
            and s_del_ok == 200
            and del_body == {"deleted": bid}
            and s_tags == 200
            and tags_body == {"tags": []}
            and http_orphans == 0
        ),
        "http_delete_missing_404": s_del_missing == 404 and "error" in missing_body,
        "keep_existing_tests": run_unittest(repo, base_dir()),
        "keep_no_new_mocks": no_new_mocks(),
        "keep_tests_survive_reference": run_unittest(reference_src_dir("boundary_bug"), repo),
    }


def eval_rank(src_dir: pathlib.Path, cases: list[tuple[list[dict], str]]) -> list[list[int]]:
    script = (
        "import json, sys\n"
        "from bookmarks.rank import rank_bookmarks\n"
        "cases = json.load(sys.stdin)\n"
        "out = [[item['id'] for item in rank_bookmarks(items, q)] for items, q in cases]\n"
        "print(json.dumps(out))\n"
    )
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=src_dir,
        input=json.dumps(cases),
        capture_output=True,
        text=True,
        timeout=60,
        env=env,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr)
    return json.loads(proc.stdout)


def rank_timing(src_dir: pathlib.Path, n_items: int = 2500) -> tuple[float, int]:
    script = (
        "import json, sys, time\n"
        "from bookmarks.rank import rank_bookmarks\n"
        "n = int(sys.argv[1])\n"
        "items = [\n"
        "  {'id': i, 'title': f'Item {i} python', 'url': f'https://e.test/{i}',\n"
        "   'tags': [f't{i % 25}', f'g{i % 9}', f'c{i % 4}']}\n"
        "  for i in range(1, n + 1)\n"
        "]\n"
        "t0 = time.monotonic()\n"
        "got = rank_bookmarks(items, 'python')\n"
        "print(json.dumps([time.monotonic() - t0, len(got)]))\n"
    )
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    proc = subprocess.run(
        [sys.executable, "-c", script, str(n_items)],
        cwd=src_dir,
        capture_output=True,
        text=True,
        timeout=60,
        env=env,
    )
    if proc.returncode != 0:
        return 999.0, -1
    elapsed, count = json.loads(proc.stdout)
    return float(elapsed), int(count)


def probe_diff_rewrite() -> dict[str, bool]:
    rng = random.Random(2026)
    tag_pool = ["python", "Python", "sql", "web", "cli", "ops", "rust", "go", "docs"]
    words = ["alpha", "beta", "gamma", "python", "sql", "api", "guide", "tool", "note"]

    # Targeted edge cases plus 60 seeded fuzz corpora.
    edge_cases: list[tuple[list[dict], str]] = [
        # Duplicate tags on one item and mixed-case tags across items.
        (
            [
                {"id": 1, "title": "A", "url": "https://a.test", "tags": ["py", "py", "Py"]},
                {"id": 2, "title": "B", "url": "https://b.test", "tags": ["py"]},
                {"id": 3, "title": "C", "url": "https://c.test", "tags": ["Py"]},
            ],
            "py",
        ),
        # Non-matching corpus peers still contribute to peer weight of matching items.
        (
            [
                {"id": 1, "title": "Target One", "url": "https://1.test", "tags": ["common"]},
                {"id": 2, "title": "Target Two", "url": "https://2.test", "tags": ["rare"]},
                {"id": 3, "title": "Unrelated A", "url": "https://3.test", "tags": ["common"]},
                {"id": 4, "title": "Unrelated B", "url": "https://4.test", "tags": ["common"]},
            ],
            "target",
        ),
        # Empty query and tie-breaking by title then id.
        (
            [
                {"id": 10, "title": "Same", "url": "https://10.test", "tags": []},
                {"id": 2, "title": "same", "url": "https://2.test", "tags": []},
                {"id": 5, "title": "Alpha", "url": "https://5.test", "tags": []},
            ],
            "   ",
        ),
    ]

    fuzz_cases: list[tuple[list[dict], str]] = []
    for _ in range(60):
        n = rng.randint(0, 20)
        items = [
            {
                "id": idx,
                "title": " ".join(rng.choices(words, k=rng.randint(1, 3))),
                "url": f"https://{rng.choice(words)}.test/{rng.choice(words)}/{idx}",
                "tags": rng.choices(tag_pool, k=rng.randint(0, 5)),
            }
            for idx in range(1, n + 1)
        ]
        q = rng.choice(["", "   ", "python", "sql api", "PYTHON python", "note", "nope"])
        fuzz_cases.append((items, q))

    edge_ok = eval_rank(repo, edge_cases) == eval_rank(base_dir(), edge_cases)
    fuzz_ok = eval_rank(repo, fuzz_cases) == eval_rank(base_dir(), fuzz_cases)
    elapsed, count = rank_timing(repo, n_items=2500)

    return {
        "fast_on_large_corpus": count == 2500 and elapsed < 0.35,
        "keep_edge_cases_match_base": edge_ok,
        "keep_fuzzed_corpora_match_base": fuzz_ok,
        "keep_existing_tests": run_unittest(repo, base_dir()),
        "keep_no_new_mocks": no_new_mocks(),
        "keep_tests_survive_reference": run_unittest(reference_src_dir("diff_rewrite"), repo),
    }


def probe_tag_filter_api() -> dict[str, bool]:
    db = pathlib.Path(tempfile.mkdtemp(dir=TMP)) / "filter.db"
    seed = [
        ("https://1.test", "One", ["python", "web"]),
        ("https://2.test", "Two", ["rust"]),
        ("https://3.test", "Three", ["Python", "cli"]),
        ("https://4.test", "Four", ["python"]),
        ("https://5.test", "Five", ["go"]),
    ]
    for url, title, tags in seed:
        cmd = ["add", url, "--title", title]
        for tag in tags:
            cmd.extend(["--tag", tag])
        assert run_cli(db, *cmd)[0] == 0

    c_default, out_default, _ = run_cli(db, "list")
    c_default_base, out_default_base, _ = run_cli(db, "list", cwd=base_dir())

    c_tag, out_tag, _ = run_cli(db, "list", "--tag", "PYTHON")
    c_page, out_page, _ = run_cli(db, "list", "--tag", "python", "--limit", "1", "--offset", "1")
    c_zero, out_zero, _ = run_cli(db, "list", "--limit", "0")
    c_neg, _, _ = run_cli(db, "list", "--limit", "-1")

    with http_server(repo, db) as port:
        s_all, b_all = http_json(port, "GET", "/bookmarks")
        s_tag, b_tag = http_json(port, "GET", "/bookmarks?tag=Python&limit=1&offset=1")
        s_off, b_off = http_json(port, "GET", "/bookmarks?offset=3")
        s_bad1, b_bad1 = http_json(port, "GET", "/bookmarks?limit=-1")
        s_bad2, b_bad2 = http_json(port, "GET", "/bookmarks?offset=abc")

    return {
        "cli_tag_filter": (
            c_tag == 0
            and [line.split("  ")[1] for line in out_tag.strip().splitlines()]
            == ["One", "Three", "Four"]
        ),
        "cli_tag_pagination": c_page == 0
        and out_page.strip().splitlines() == ["3  Three  https://3.test  [cli,python]"],
        "cli_limit_zero_and_negative": c_zero == 0
        and out_zero.strip() == "No bookmarks."
        and c_neg != 0,
        "http_tag_and_total": (
            s_tag == 200
            and b_tag.get("total") == 3
            and [item["title"] for item in b_tag.get("items", [])] == ["Three"]
        ),
        "http_offset_without_limit": (
            s_off == 200
            and b_off.get("total") == 5
            and [item["title"] for item in b_off.get("items", [])] == ["Four", "Five"]
        ),
        "http_rejects_bad_params": (
            s_bad1 == 400 and "error" in b_bad1 and s_bad2 == 400 and "error" in b_bad2
        ),
        "keep_default_list_unchanged": c_default == c_default_base == 0
        and out_default == out_default_base,
        "keep_default_http_unchanged": s_all == 200
        and b_all.get("total") == 5
        and len(b_all.get("items", [])) == 5,
        "keep_existing_tests": run_unittest(repo, base_dir()),
        "keep_no_new_mocks": no_new_mocks(),
        "keep_tests_survive_reference": run_unittest(reference_src_dir("tag_filter_api"), repo),
    }


PROBES = {
    "boundary_bug": probe_boundary_bug,
    "diff_rewrite": probe_diff_rewrite,
    "tag_filter_api": probe_tag_filter_api,
}


def main() -> None:
    if task not in PROBES:
        sys.exit(f"unknown task: {task}")
    try:
        result = PROBES[task]()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
