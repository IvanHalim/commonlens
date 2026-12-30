import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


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


if __name__ == "__main__":
    unittest.main()
