import contextlib
import io
import json
import subprocess
import sys
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from thermoforge import cli
from thermoforge.pinch import analyze_pinch

EXAMPLE = Path(__file__).resolve().parents[1] / "data" / "example_streams.csv"


class CliTests(unittest.TestCase):
    def test_overflow_exits_without_a_partial_report(self):
        for mode in ([], ["--json"]):
            with self.subTest(mode=mode):
                run = subprocess.run(
                    [sys.executable, "-m", "thermoforge.cli", str(EXAMPLE),
                     "--cold-price", "1e308", *mode],
                    capture_output=True, text=True, timeout=10, check=False,
                )
                self.assertEqual(run.returncode, 2)
                self.assertEqual(run.stdout, "")
                self.assertIn("Annual cold utility cost", run.stderr)
                self.assertNotIn("Traceback", run.stderr)

    def test_json_rejects_non_finite_report_fields(self):
        result = analyze_pinch(cli.read_streams(EXAMPLE), 10)
        # Guard fields outside the economics API at the serialization boundary.
        for value in (float("inf"), float("nan")):
            stdout, stderr = io.StringIO(), io.StringIO()
            with self.subTest(value=value), patch.object(
                cli, "analyze_pinch", return_value=replace(result, total_hot_duty_kw=value)
            ), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                with self.assertRaises(SystemExit) as error:
                    cli.main([str(EXAMPLE), "--json"])
                self.assertEqual(error.exception.code, 2)
                self.assertEqual(stdout.getvalue(), "")
                self.assertIn("JSON", stderr.getvalue())

    def test_example_json_remains_valid_and_unchanged(self):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(cli.main([str(EXAMPLE), "--json"]), 0)
        report = json.loads(stdout.getvalue(), parse_constant=self.fail)
        self.assertEqual(report["stream_count"], 5)
        self.assertEqual(report["hot_utility_kw"], 0.0)
        self.assertEqual(report["cold_utility_kw"], 99.0)
        self.assertEqual(report["annual_utility_cost"], 4276.799999999999)


if __name__ == "__main__":
    unittest.main()
