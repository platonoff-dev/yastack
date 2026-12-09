from tests.test_cli import CliTest

FILE = "# work\n2026-03-02 call  bob note:a due:2026-03-14 note:b\n\n# home\nwater plants\n"


class RewriteTest(CliTest):
    def test_pri_changes_only_the_priority(self):
        self.write(FILE)
        self.todo("pri", "2", "A")
        self.assertEqual(self.path.read_text(), FILE.replace("2026-03-02", "(A) 2026-03-02"))

    def test_ids_stay_line_numbers_after_a_change(self):
        self.write(FILE)
        self.todo("pri", "2", "A")
        self.todo("done", "5")
        self.assertTrue(self.path.read_text().endswith("\nx 2026-03-10 water plants\n"))

    def test_archive_moves_lines_unchanged(self):
        self.write("# keep\nx 2026-03-01 a  note:1 note:2\nb\n")
        self.todo("archive")
        self.assertEqual(self.path.read_text(), "# keep\nb\n")
        done = self.path.with_name("done.txt").read_text()
        self.assertEqual(done, "x 2026-03-01 a  note:1 note:2\n")


del CliTest
