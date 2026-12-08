import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

from hits.parse import parse_line, read_log
from hits.timeutil import parse_clf_time

LINE = (
    '203.0.113.9 - - [10/Oct/2026:13:55:36 +0200] "GET /cart?id=7 HTTP/1.1" 404 - '
    '"https://example.com/" "Mozilla/5.0 (X11)" 42'
)


class ParseLineTest(unittest.TestCase):
    def test_fields(self):
        req = parse_line(LINE)
        self.assertEqual(req.ip, "203.0.113.9")
        self.assertEqual(req.method, "GET")
        self.assertEqual(req.path, "/cart?id=7")
        self.assertEqual(req.status, 404)
        self.assertEqual(req.referrer, "https://example.com/")
        self.assertEqual(req.agent, "Mozilla/5.0 (X11)")
        self.assertEqual(req.duration_ms, 42)

    def test_dash_size_is_zero(self):
        self.assertEqual(parse_line(LINE).size, 0)

    def test_time_keeps_offset(self):
        time = parse_line(LINE).time
        self.assertEqual(time.utcoffset(), timedelta(hours=2))
        self.assertEqual(time.astimezone(UTC), datetime(2026, 10, 10, 11, 55, 36, tzinfo=UTC))

    def test_malformed_lines(self):
        self.assertIsNone(parse_line("garbage"))
        self.assertIsNone(parse_line(""))
        self.assertIsNone(parse_line(LINE.replace("10/Oct/2026", "10/Foo/2026")))

    def test_ipv6_client(self):
        req = parse_line(LINE.replace("203.0.113.9", "2001:db8::17"))
        self.assertEqual(req.ip, "2001:db8::17")


class ReadLogTest(unittest.TestCase):
    def test_skips_lines_that_do_not_parse(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "access.log"
            path.write_text(f"{LINE}\nnot a log line\n\n{LINE}\n")
            reqs = list(read_log(path))
        self.assertEqual(len(reqs), 2)
        self.assertEqual(reqs[1].status, 404)


class ParseTimeTest(unittest.TestCase):
    def test_negative_offset(self):
        time = parse_clf_time("01/Jan/2026:23:30:00 -0500")
        self.assertEqual(time.astimezone(UTC), datetime(2026, 1, 2, 4, 30, tzinfo=UTC))

    def test_rejects_bad_offset(self):
        with self.assertRaises(ValueError):
            parse_clf_time("01/Jan/2026:23:30:00 CET")


if __name__ == "__main__":
    unittest.main()
