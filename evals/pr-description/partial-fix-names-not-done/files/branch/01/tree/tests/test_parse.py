import unittest

from tally.parse import ParseError, parse_line, parse_log


class ParseTest(unittest.TestCase):
    def test_parses_entry(self):
        entry = parse_line("2026-01-05 09:00-10:30 acme fixed the importer")
        self.assertEqual(entry.project, "acme")
        self.assertEqual(entry.minutes, 90)
        self.assertEqual(entry.note, "fixed the importer")

    def test_skips_blank_and_comment_lines(self):
        self.assertEqual(parse_log("\n# comment\n"), [])

    def test_rejects_garbage(self):
        with self.assertRaises(ParseError):
            parse_line("not a log line")

    def test_rejects_end_before_start(self):
        with self.assertRaises(ParseError):
            parse_line("2026-01-05 10:00-09:00 acme")

    def test_counts_duplicate_entries_once(self):
        line = "2026-01-05 09:00-10:30 acme importer\n"
        self.assertEqual(len(parse_log(line + line)), 1)

    def test_names_every_bad_line(self):
        with self.assertRaises(ParseError) as caught:
            parse_log("# week 1\noops\n2026-01-05 09:00-10:30 acme\n2026-01-05 10:00-09:00 acme\n")
        self.assertEqual(
            str(caught.exception),
            "line 2: cannot parse: 'oops'\nline 4: end before start: '2026-01-05 10:00-09:00 acme'",
        )
