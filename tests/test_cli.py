"""End-to-end tests for the documented CSV-to-report workflow."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class CliTest(unittest.TestCase):
    def run_cli(self, csv_file: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "thermoforge.cli", str(csv_file), "--dt-min", "10", "--json"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=15,
        )

    def test_example_streams(self):
        result = self.run_cli(ROOT / "data" / "example_streams.csv")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        report = json.loads(result.stdout)
        self.assertEqual(report["stream_count"], 5)
        self.assertEqual(report["dt_min_c"], 10)
        self.assertAlmostEqual(report["hot_utility_kw"], 0)
        self.assertAlmostEqual(report["cold_utility_kw"], 99)
        self.assertAlmostEqual(
            report["total_hot_process_duty_kw"] + report["hot_utility_kw"],
            report["total_cold_process_duty_kw"] + report["cold_utility_kw"],
        )
        expected_cold_gj = 99 * 8000 * 0.0036
        self.assertAlmostEqual(report["annual_hot_utility_gj"], 0)
        self.assertAlmostEqual(report["annual_cold_utility_gj"], expected_cold_gj)
        self.assertEqual(report["currency"], "USD")
        self.assertAlmostEqual(report["annual_utility_cost"], expected_cold_gj * 1.5, places=2)

    def test_missing_required_column_prints_error_without_report(self):
        with tempfile.TemporaryDirectory() as temp:
            csv_file = Path(temp) / "missing-column.csv"
            csv_file.write_text("name,kind,supply_c,target_c\nH1,hot,150,100\n", encoding="utf-8")
            result = self.run_cli(csv_file)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("CSV is missing required columns: cp_kw_per_k", result.stderr)
        self.assertEqual(result.stdout, "")
