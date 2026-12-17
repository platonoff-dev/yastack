import contextlib
import io
import tempfile
import unittest

from tally.cli import main


class CliTest(unittest.TestCase):
    def test_negative_rate_is_an_error(self):
        with tempfile.NamedTemporaryFile("w", suffix=".log") as log:
            log.write("2026-01-05 09:00-10:00 acme a\n")
            log.flush()
            with (
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as exit_,
            ):
                main(["invoice", log.name, "--rate", "-50"])
        self.assertEqual(exit_.exception.code, 2)
