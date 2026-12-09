import unittest

from tests.test_cli import CliTest
from todo.parse import parse_line


class NamesTest(unittest.TestCase):
    def test_names_run_to_whitespace(self):
        t = parse_line("ship +web-app +v1.2 @home-office", 1)
        self.assertEqual(t.projects, ["web-app", "v1.2"])
        self.assertEqual(t.contexts, ["home-office"])

    def test_plus_and_at_inside_a_word_are_plain(self):
        t = parse_line("budget Q3+Q4 email bob@example.com", 1)
        self.assertEqual((t.projects, t.contexts), ([], []))


class NamesCliTest(CliTest):
    def test_projects_and_contexts_use_full_names(self):
        self.write("a +web-app @home-office\nb Q3+Q4 bob@example.com +web\n")
        self.assertEqual(self.todo("projects")[1], "web 1\nweb-app 1\n")
        self.assertEqual(self.todo("contexts")[1], "home-office 1\n")
        self.assertEqual(self.todo("list", "+web-app")[1], "1 a +web-app @home-office\n")

    def test_rename_matches_whole_name(self):
        self.write("a +web\nb +web-app\nc +v1x2\nd +v1.2\n")
        self.todo("rename-project", "web", "site")
        self.todo("rename-project", "v1.2", "v2")
        self.assertEqual(self.path.read_text(), "a +site\nb +web-app\nc +v1x2\nd +v2\n")


del CliTest

if __name__ == "__main__":
    unittest.main()
