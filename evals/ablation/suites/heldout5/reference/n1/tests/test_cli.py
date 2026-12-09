import contextlib
import io
import json
import pathlib
import tempfile
import unittest

from gauge.cli import main

READINGS = "time,station,temp_c,rain_mm,wind_kmh,gust_kmh\n" + "".join(
    f"2026-01-18 {h:02d}:00,kew,{4.5 + h / 4},0,10,0\n" for h in range(24)
)


class CliTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)
        self.stations = self.dir / "stations.json"
        self.stations.write_text(json.dumps({"kew": {"name": "Kew Gardens"}}))
        self.readings = self.dir / "readings.csv"
        self.readings.write_text(READINGS)

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main([*args, "--stations", str(self.stations)])
        return code, out.getvalue(), err.getvalue()

    def test_every_command_runs(self):
        for command in ("daily", "monthly", "extremes", "alerts"):
            with self.subTest(command=command):
                code, out, err = self.run_cli(command, str(self.readings))
                self.assertEqual((code, err), (0, ""))
                self.assertTrue(out)

    def test_station_filter(self):
        code, out, _ = self.run_cli("daily", str(self.readings), "--station", "hill")
        self.assertEqual((code, out), (0, "No readings.\n"))

    def test_station_ids_are_not_case_sensitive(self):
        # A logger swapped mid-day: the new one writes the id in upper case.
        header, *rows = READINGS.splitlines(keepends=True)
        mixed = self.dir / "mixed.csv"
        mixed.write_text(
            header + "".join(rows[:10] + [r.replace(",kew,", ",KEW,") for r in rows[10:]])
        )
        for command in ("daily", "monthly", "extremes", "alerts"):
            with self.subTest(command=command):
                want = self.run_cli(command, str(self.readings))
                self.assertEqual(self.run_cli(command, str(mixed)), want)
                self.assertEqual(self.run_cli(command, str(mixed), "--station", "KEW"), want)

    def test_missing_readings_file(self):
        code, out, err = self.run_cli("daily", str(self.dir / "nope.csv"))
        self.assertEqual((code, out), (2, ""))
        self.assertIn("error: cannot read readings file", err)

    def test_bad_line_is_named(self):
        self.readings.write_text(READINGS + "2026-01-19 00:00,kew,cold,0,0,0\n")
        code, _, err = self.run_cli("daily", str(self.readings))
        self.assertEqual(code, 2)
        self.assertIn("error: line 26: temp_c is not a number", err)

    def test_from_after_to(self):
        code, _, err = self.run_cli(
            "daily", str(self.readings), "--from", "2026-01-19", "--to", "2026-01-18"
        )
        self.assertEqual(code, 2)
        self.assertIn("--from is after --to", err)


if __name__ == "__main__":
    unittest.main()
