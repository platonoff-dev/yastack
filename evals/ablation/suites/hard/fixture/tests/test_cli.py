import contextlib
import io
import os
import pathlib
import tempfile
import unittest
from unittest import mock

from todo.cli import main

TODAY = "2026-03-10"


class CliTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = pathlib.Path(self.dir.name) / "todo.txt"
        patcher = mock.patch.dict(os.environ, {"TODO_TODAY": TODAY})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.dir.cleanup)

    def write(self, text):
        self.path.write_text(text)

    def todo(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = main(["--file", str(self.path), *args])
        return code, out.getvalue()

    def test_add_sets_creation_date(self):
        self.todo("add", "(B)", "buy milk", "@shop")
        self.assertEqual(self.path.read_text(), "(B) 2026-03-10 buy milk @shop\n")

    def test_list_orders_by_priority(self):
        self.write("buy milk\n(B) call mom\n(A) pay rent\n")
        _, out = self.todo("list")
        self.assertEqual(out.split("\n")[:3], ["3 (A) pay rent", "2 (B) call mom", "1 buy milk"])

    def test_list_hides_future_threshold(self):
        self.write("now\nlater t:2026-04-01\n")
        self.assertEqual(self.todo("list")[1], "1 now\n")
        self.assertIn("later", self.todo("list", "--all")[1])

    def test_list_filters(self):
        self.write("a +house\nb +work @phone\nc +work due:2026-03-20\n")
        self.assertEqual(self.todo("list", "+work", "@phone")[1], "2 b +work @phone\n")
        self.assertEqual(self.todo("list", "due<2026-04-01")[1], "3 c +work due:2026-03-20\n")

    def test_done_moves_priority_to_tag(self):
        self.write("(A) 2026-03-01 pay rent\n")
        self.todo("done", "1")
        self.assertEqual(self.path.read_text(), "x 2026-03-10 2026-03-01 pay rent pri:A\n")

    def test_done_unknown_id_fails(self):
        self.write("pay rent\n")
        self.assertEqual(self.todo("done", "5")[0], 1)
        self.assertEqual(self.path.read_text(), "pay rent\n")

    def test_projects_counts_open_tasks(self):
        self.write("a +house\nb +house +work\nx 2026-03-01 c +work\n")
        self.assertEqual(self.todo("projects")[1], "house 2\nwork 1\n")

    def test_overdue(self):
        self.write("late due:2026-03-07\nfine due:2026-03-12\n")
        self.assertEqual(self.todo("overdue")[1], "1 late due:2026-03-07 (3d late)\n")

    def test_rename_project(self):
        self.write("a +house\nb +work\n")
        self.todo("rename-project", "house", "home")
        self.assertEqual(self.path.read_text(), "a +home\nb +work\n")


if __name__ == "__main__":
    unittest.main()
