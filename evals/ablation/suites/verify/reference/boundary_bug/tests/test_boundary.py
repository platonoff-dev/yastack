import json
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from bookmarks.api import make_server
from bookmarks.service import BookmarkService
from bookmarks.store import Store


class BoundaryDeleteTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "bookmarks.db"
        self.service = BookmarkService(Store(self.db_path))
        self.server = make_server(self.service, port=0)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        self._tmp.cleanup()

    def _req(self, method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"} if data is not None else {}
        req = Request(
            f"http://127.0.0.1:{self.port}{path}", data=data, headers=headers, method=method
        )
        try:
            with urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_delete_cascades_tags_in_sqlite_and_http(self) -> None:
        status, created = self._req(
            "POST",
            "/bookmarks",
            {"url": "https://a.test", "title": "Alpha", "tags": ["python", "sql"]},
        )
        self.assertEqual(status, 201)
        bid = created["id"]

        status, deleted = self._req("DELETE", f"/bookmarks/{bid}")
        self.assertEqual(status, 200)
        self.assertEqual(deleted, {"deleted": bid})

        status, tags = self._req("GET", "/tags")
        self.assertEqual(status, 200)
        self.assertEqual(tags, {"tags": []})

        with sqlite3.connect(self.db_path) as conn:
            remaining = conn.execute("SELECT COUNT(*) FROM bookmark_tags").fetchone()[0]
        self.assertEqual(remaining, 0)

    def test_delete_missing_returns_404(self) -> None:
        status, payload = self._req("DELETE", "/bookmarks/999")
        self.assertEqual(status, 404)
        self.assertIn("error", payload)


if __name__ == "__main__":
    unittest.main()
