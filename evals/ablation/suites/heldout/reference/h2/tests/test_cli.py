import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from hits.cli import main

BROWSER = "Mozilla/5.0 (X11; Linux x86_64) Firefox/132.0"
CRAWLER = "Mozilla/5.0 (compatible; Googlebot/2.1)"


def line(path, status=200, ms=10, time="09:15:00", ip="203.0.113.9", agent=BROWSER, size=100):
    return (
        f'{ip} - - [05/Jan/2026:{time} +0000] "GET {path} HTTP/1.1" {status} {size} '
        f'"-" "{agent}" {ms}\n'
    )


LOG = (
    line("/cart?id=1", ms=30, size=1000)
    + line("/cart?id=2", ms=50, ip="203.0.113.10", size=2000)
    + line("/cart", status=500, ms=70, time="10:01:00", size=50)
    + line("/login", ms=12, time="10:30:00", ip="203.0.113.10")
    + line("/api/orders", status=502, ms=900, time="11:00:00", size=0)
    + line("/robots.txt", ms=1, agent=CRAWLER)
)


class CliTest(unittest.TestCase):
    def run_cli(self, *args, log=LOG):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "access.log"
            path.write_text(log)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = main([args[0], str(path), *args[1:]])
        self.assertEqual(code, 0)
        return out.getvalue().splitlines()

    def test_summary(self):
        self.assertEqual(
            self.run_cli("summary"),
            [
                "requests  5",
                "errors    2 (40.0%)",
                "bytes     3150",
                "p50       50ms",
                "p95       900ms",
                "p99       900ms",
            ],
        )

    def test_top_paths_strip_query(self):
        self.assertEqual(
            self.run_cli("top"),
            ["     3  /cart", "     1  /api/orders", "     1  /login"],
        )

    def test_top_by_ip_with_limit(self):
        self.assertEqual(self.run_cli("top", "--by", "ip", "-n", "1"), ["     3  203.0.113.9"])

    def test_errors(self):
        self.assertEqual(
            self.run_cli("errors"),
            ["server errors: 2", "     1  502 /api/orders", "     1  500 /cart"],
        )

    def test_paths(self):
        self.assertEqual(
            self.run_cli("paths", "-n", "2"),
            [
                "path         requests      avg      p95",
                "/cart               3     50ms     70ms",
                "/api/orders         1    900ms    900ms",
            ],
        )

    def test_hourly(self):
        self.assertEqual(self.run_cli("hourly"), ["09:00  2", "10:00  2", "11:00  1"])

    def test_bots_are_excluded_by_default(self):
        self.assertNotIn("     1  /robots.txt", self.run_cli("top"))
        self.assertIn("     1  /robots.txt", self.run_cli("top", "--include-bots"))

    def test_exclude_path_prefixes(self):
        self.assertEqual(
            self.run_cli("top", "--exclude", "/cart", "--exclude", "/api"), ["     1  /login"]
        )
        self.assertEqual(self.run_cli("summary", "--exclude", "/")[0], "No requests.")

    def test_no_requests(self):
        self.assertEqual(self.run_cli("summary", log="junk\n"), ["No requests."])

    def test_missing_file(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(main(["summary", "/nonexistent/access.log"]), 1)
        self.assertIn("cannot read", err.getvalue())


class LimitTest(unittest.TestCase):
    def test_rejects_limit_below_one(self):
        for command in ("top", "paths"):
            with (
                self.subTest(command=command),
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as exit_,
            ):
                main([command, "access.log", "-n", "0"])
            self.assertEqual(exit_.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
