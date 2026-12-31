import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class CliTests(unittest.TestCase):
    def call(self, *args):
        return subprocess.run([sys.executable, "-m", "commonlens", *args], capture_output=True, text=True)

    def test_export_validate_and_compare(self):
        with tempfile.TemporaryDirectory() as temp:
            dataset = str(Path(temp) / "demo.json")
            output = str(Path(temp) / "result.json")
            self.assertEqual(self.call("export-demo", "--output", dataset).returncode, 0)
            result = self.call("validate", dataset)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(json.loads(result.stdout)["valid"])
            result = self.call("compare", "--data", dataset, "--k", "6", "--output", output)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(json.loads(Path(output).read_text())["runs"]), 5)

    def test_bad_input_returns_nonzero(self):
        result = self.call("compare", "--k", "0")
        self.assertEqual(result.returncode, 2)
        self.assertIn("k must", result.stderr)

    def test_inspection_roundtrip_across_cli_invocations(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "report.json"
            result = self.call("inspect", "energy-01", "--output", str(output))
            self.assertEqual(result.returncode, 0, result.stderr)
            original = json.loads(output.read_text())
            args = ("--import-assessment", str(output))
            result = self.call(
                "inspect", "energy-01", *args, "--finding", "f1", "--review", "disputed", "--note", "Satire?"
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            original["findings"][0].update(review="disputed", note="Satire?")
            self.assertEqual(json.loads(result.stdout), original)
            self.assertEqual(self.call("inspect", "energy-02", *args).returncode, 2)
            self.assertEqual(self.call("inspect", "energy-01", *args, "--contextual").returncode, 2)
            self.assertEqual(
                self.call("inspect", "energy-01", *args, "--finding", "bogus", "--note", "x").returncode, 2
            )

    def test_inspection_reports_missing_credentials_without_offline_fallback(self):
        with patch.dict(os.environ, COMMONLENS_API_KEY=""):
            result = self.call("inspect", "energy-01", "--contextual")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["status"], "failed")

    def test_compare_accepts_all_ranking_settings(self):
        result = self.call(
            "compare",
            "--hostility-penalty",
            "0",
            "--exploration",
            "0.8",
            "--relevance-floor",
            "0.3",
            "--min-ratings",
            "20",
            "--bridge-weight",
            "0.6",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["request"]["options"]["hostility_penalty"], 0)
        self.assertEqual(data["baseline"]["options"]["hostility_penalty"], 0.25)
        self.assertEqual(data["baseline"]["options"]["relevance_floor"], 0.3)
        self.assertTrue(data["runs"]["commonlens"]["changes"])


if __name__ == "__main__":
    unittest.main()
