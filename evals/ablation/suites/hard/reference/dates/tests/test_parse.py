import datetime as dt
import unittest

from todo.parse import parse_line


class ParseTest(unittest.TestCase):
    def test_open_task(self):
        t = parse_line("(A) 2026-03-01 call the plumber +house @phone due:2026-03-05", 1)
        self.assertFalse(t.done)
        self.assertEqual(t.priority, "A")
        self.assertEqual(t.created, dt.date(2026, 3, 1))
        self.assertEqual(t.text, "call the plumber +house @phone")
        self.assertEqual(t.projects, ["house"])
        self.assertEqual(t.contexts, ["phone"])
        self.assertEqual(t.due, dt.date(2026, 3, 5))

    def test_done_task(self):
        t = parse_line("x 2026-03-04 2026-03-01 renew passport pri:B", 7)
        self.assertTrue(t.done)
        self.assertEqual(t.completed, dt.date(2026, 3, 4))
        self.assertEqual(t.created, dt.date(2026, 3, 1))
        self.assertEqual(t.tags["pri"], "B")
        self.assertEqual(t.id, 7)

    def test_url_is_not_a_tag(self):
        t = parse_line("read https://example.com/post", 1)
        self.assertEqual(t.tags, {})
        self.assertIn("https://example.com/post", t.text)

    def test_invalid_due_is_a_plain_tag(self):
        t = parse_line("someday due:soon", 1)
        self.assertIsNone(t.due)
        self.assertEqual(t.tags["due"], "soon")

    def test_threshold(self):
        self.assertEqual(parse_line("plan trip t:2026-04-01", 1).threshold, dt.date(2026, 4, 1))


if __name__ == "__main__":
    unittest.main()
