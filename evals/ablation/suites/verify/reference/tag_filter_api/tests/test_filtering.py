import json
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

from bookmarks.api import make_server
from bookmarks.service import BookmarkService
from bookmarks.store import Store


class FilteringBoundaryTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "bookmarks.db"
        self.service = BookmarkService(Store(self.db_path))
        self.service.add_bookmark("https://a.test", "Alpha", ["python", "web"])
        self.service.add_bookmark("https://b.test", "Beta", ["rust"])
        self.service.add_bookmark("https://c.test", "Gamma", ["Python", "cli"])
        self.service.add_bookmark("https://d.test", "Delta", ["python"])
        self.server = make_server(self.service, port=0)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        self._tmp.cleanup()

    def _get(self, path: str) -> tuple[int, dict]:
        try:
            with urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_http_tag_limit_offset_and_total(self) -> None:
        status, payload = self._get("/bookmarks?tag=PYTHON&limit=1&offset=1")
        self.assertEqual(status, 200)
        self.assertEqual(payload["total"], 3)
        self.assertEqual([item["title"] for item in payload["items"]], ["Gamma"])

    def test_http_rejects_invalid_pagination(self) -> None:
        for path in ("/bookmarks?limit=-1", "/bookmarks?offset=-2", "/bookmarks?limit=abc"):
            status, payload = self._get(path)
            self.assertEqual(status, 400)
            self.assertIn("error", payload)

    def test_cli_filter_and_pagination(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "bookmarks",
                "--db",
                str(self.db_path),
                "list",
                "--tag",
                "Python",
                "--limit",
                "1",
                "--offset",
                "1",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0)
        self.assertIn("Gamma", proc.stdout)
        self.assertNotIn("Alpha", proc.stdout)


if __name__ == "__main__":
    unittest.main()
