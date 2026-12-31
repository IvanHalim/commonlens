import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from commonlens.cli import main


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

    def test_old_assessment_keeps_provenance_and_edits_across_rescan_attempts(self):
        examples = Path(__file__).resolve().parents[1] / "examples"
        old = json.loads((examples / "inspection_v02.json").read_text("utf-8"))["assessments"]["note-22"]
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "old.json"
            target.write_text(json.dumps(old), encoding="utf-8")
            args = [
                "inspect",
                "note-22",
                "--data",
                str(examples / "inspection_cases.json"),
                "--output",
                str(target),
            ]
            edit = ["--import-assessment", str(target), "--finding", "f1", "--note", "Check the speaker"]
            self.assertEqual(main(args + edit), 0)
            old["findings"][0]["note"] = "Check the speaker"
            self.assertEqual(json.loads(target.read_text("utf-8")), old)
            saved = target.read_bytes()
            for extra in ([], ["--contextual", "--send-to", "https://example.invalid/chat/completions"]):
                with patch("commonlens.cli.inspect_item") as analyze, redirect_stderr(StringIO()) as error:
                    with self.assertRaises(SystemExit) as exit_info:
                        main(args + extra)
                    self.assertEqual(exit_info.exception.code, 2)
                    self.assertIn("already exists", error.getvalue())
                    analyze.assert_not_called()
                    self.assertEqual(target.read_bytes(), saved)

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
