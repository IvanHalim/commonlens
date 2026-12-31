"""All passages, rights, reviewer IDs, returned judgments and model responses here are fictional."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from commonlens.data import load_dataset
from commonlens.models import fingerprint, item_text
from scripts.evaluate_scenarios import main
from scripts.inspection_evaluation import INSPECTION_COMMIT, check_manifest, evaluate

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
ENDPOINT = "https://example.invalid/v1/chat/completions"
CONFIG = {
    "COMMONLENS_MODEL": "synthetic-test-model",
    "COMMONLENS_ENDPOINT": ENDPOINT,
    "COMMONLENS_API_KEY": "test-only-secret",
}


def passage(item):
    return {
        "id": item.id,
        "language": "en",
        "document_id": item.id,
        "family": item.id.split("-")[0],
        "context": "letters",
        "text_fingerprint": fingerprint(item),
        "split": "reserved",
        "provenance": {
            "title": item.title,
            "url": "reading_cases.json#" + item.id,
            "published": item.published_at,
            "retrieved": "2026-12-31",
            "boundaries": "whole letter",
            "attribution": "synthetic fixture",
            "omissions": "none",
            "normalization": "none",
        },
        "rights": {
            "basis": "synthetic fixture",
            "local_storage": True,
            "public_release": False,
            "provider_transfer": item.id != "dye-a",
        },
    }


def response(*findings, status="completed"):
    content = json.dumps({"status": status, "limitations": ["Mock only"], "findings": findings})
    return json.dumps({"choices": [{"finish_reason": "stop", "message": {"content": content}}]}).encode()


class Unlabelled(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        corpus = EXAMPLES / "reading_cases.json"
        self.data = load_dataset(corpus)
        self.manifest = {
            "schema_version": 2,
            "origin": "user_supplied",
            "review_status": "unreviewed",
            "dataset_fingerprint": self.data.fingerprint(),
            "selection": "All synthetic workshop letters, solely for integration testing",
            "cases": [passage(item) for item in self.data.items],
        }
        self.inputs = {"corpus": corpus, "manifest": self.save("manifest", self.manifest)}
        self.args = ["--corpus", str(corpus), "--manifest", str(self.inputs["manifest"])]
        env = patch.dict(os.environ, CONFIG, clear=True)
        env.start()
        self.addCleanup(env.stop)
        wire = patch("commonlens.provider._post", side_effect=AssertionError("Unexpected transmission"))
        self.post = wire.start()
        self.addCleanup(wire.stop)

    def save(self, filename, data):
        path = self.root / (filename + ".json")
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def reviews(self, *rows):
        judgments = []
        for key, reviewer, category, expectation in rows:
            item = self.data.item(key)
            judgments.append(
                {
                    "id": key,
                    "reviewer": reviewer,
                    "category": category,
                    "expectation": expectation,
                    "text_fingerprint": fingerprint(item),
                    "evidence": [item.body],
                    "rationale": "Test-only mock rationale",
                }
            )
        return self.save(
            "reviews",
            {
                "source": "Fabricated test",
                "method": "Schema validation",
                "rubric_version": "1",
                "judgments": judgments,
            },
        )

    def test_provenance_grouping_permissions_and_staleness(self):
        check_manifest(self.data, self.manifest)
        for field, value in (
            ("expectation", "benign"),
            ("scope", "category"),
            ("text_fingerprint", "stale"),
            ("document_id", "clock-b"),
            ("split", "development"),
            ("context", ""),
            ("provenance.retrieved", "yesterday"),
            ("provenance.published", "2026-12-31"),
            ("provenance.title", "Other"),
            ("rights.local_storage", False),
            ("rights.basis", ""),
            ("rights.provider_transfer", 1),
            ("rights.public_release", None),
        ):
            manifest = deepcopy(self.manifest)
            case = manifest["cases"][0]
            if "." in field:
                key, field = field.split(".")
                case = case[key]
            case[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                check_manifest(self.data, manifest)
        with self.assertRaises(ValueError):
            check_manifest(self.data, {**self.manifest, "dataset_fingerprint": "stale"})

    def test_unreviewed_offline_run_and_exact_saved_binding(self):
        out = self.root / "report.json"
        console = io.StringIO()
        with redirect_stdout(console), patch("scripts.inspection_evaluation.provider_info") as config:
            self.assertEqual(main([*self.args, "--output", str(out)]), 0)
            config.assert_not_called()
        self.assertIn("unavailable", console.getvalue())
        report = json.loads(out.read_text())
        self.assertNotIn("feed", report)
        self.assertNotIn("inspection", report)
        run = report["evaluation"]
        for field in ("reference_metrics", "review_comparison", "finding_quality"):
            self.assertIsNone(run[field])
        self.assertEqual(run["review_coverage"]["judgments"], 0)
        self.assertEqual(run["composition"]["unique_texts"], 20)
        self.assertIsNone(run["contextual_plan"]["destination"])
        self.assertEqual(run["contextual_plan"]["excluded"]["dye-a"], "provider_transfer_denied")
        offline = run["offline"]
        self.assertEqual(offline["code_commit"], INSPECTION_COMMIT)
        self.assertEqual(datetime.fromisoformat(offline["started_utc"]).utcoffset().total_seconds(), 0)
        self.assertEqual(offline["attempted_ids"], list(offline["assessments"]))
        self.assertNotIn("benign_clear", offline["counts"])
        self.assertNotIn("positive_category_detected", offline["counts"])
        self.assertEqual(offline["by_category"]["support"][1], 20)
        self.assertEqual(offline["counts"]["flagged"][0], len(offline["flagged_ids"]))
        saved = evaluate(self.root, **self.inputs, saved=out, saved_run="offline")["saved"]
        self.assertEqual(saved["run_id"], offline["run_id"])
        self.assertEqual(saved["counts"], offline["counts"])
        run["manifest_fingerprint"] = "stale"
        with self.assertRaisesRegex(ValueError, "manifest"):
            evaluate(self.root, **self.inputs, saved=self.save("stale", report))
        self.post.assert_not_called()

    def test_scope_of_synthetic_reference_cannot_exclude_an_actual_reading(self):
        prior = json.loads((EXAMPLES / "reading_manifest.json").read_text())
        prior["cases"][0].update(category="choice", expectation="out_of_scope")
        key = prior["cases"][0]["id"]
        result = evaluate(
            self.root,
            corpus=self.inputs["corpus"],
            manifest=self.save("prior", prior),
            reviews=self.reviews((key, "mock", "support", "positive")),
        )
        self.assertEqual(result["offline"]["excluded"][key], "out_of_scope")
        observed = result["review_comparison"]["runs"]["offline"]
        self.assertEqual(observed["counts"]["positive_category_detected"], [1, 1])

    def test_preview_without_a_provider_and_no_consent(self):
        with patch.dict(os.environ, clear=True), redirect_stderr(io.StringIO()):
            preview = evaluate(self.root, **self.inputs, contextual=True)["contextual"]
            self.assertEqual(preview["status"], "preview")
            self.assertIsNone(preview["plan"]["model"])
            self.assertEqual(preview["plan"]["planned_requests"], 5)
            with self.assertRaisesRegex(ValueError, "No requests sent"):
                evaluate(self.root, **self.inputs, contextual=True, send_to=ENDPOINT)
        self.post.assert_not_called()

    def test_mock_wire_interruption_and_paired_review_replay(self):
        reviews = self.reviews(
            ("dye-a", "mock-A", "support", "positive"),
            ("dye-b", "mock-A", "support", "positive"),
            ("stage-a", "mock-A", "choice", "positive"),
            ("stage-a", "mock-B", "choice", "uncertain"),
            ("stage-a", "mock-B", "support", "out_of_scope"),
            ("stage-b", "mock-B", "support", "benign"),
            ("clock-a", "mock-A", "support", "benign"),
            ("clock-b", "mock-A", "support", "benign"),
        )
        finding = {
            "category": "choice",
            "status": "tentative",
            "quotes": ["Dissent means betrayal."],
            "explanation": "Test only",
            "limitations": ["Mock only"],
        }
        self.post.side_effect = [
            b"invalid",
            response(finding, {**finding, "quotes": ["absent"]}),
            response(status="insufficient_context"),
            response(),
            KeyboardInterrupt(),
        ]
        out = self.root / "wire.json"
        with redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()):
            status = main(
                [
                    *self.args,
                    "--reviews",
                    str(reviews),
                    "--contextual",
                    "--max-requests",
                    "6",
                    "--send-to",
                    ENDPOINT,
                    "--output",
                    str(out),
                ]
            )
        self.assertEqual(status, 130)
        self.assertEqual(self.post.call_count, 5)
        self.assertNotIn(CONFIG["COMMONLENS_API_KEY"], out.read_text())
        result = json.loads(out.read_text())["evaluation"]
        run = result["contextual"]
        self.assertEqual(run["attempted_ids"], run["plan"]["ids"][:5])
        self.assertEqual(run["completed_ids"], ["clock-a"])
        self.assertIsNone(run["usage"])
        self.assertIsNone(run["plan"]["estimated_cost"])
        for call, key in zip(self.post.call_args_list, run["attempted_ids"]):
            payload = call.args[1]
            user = json.loads(payload)["messages"][1]
            self.assertEqual(json.loads(user["content"]), {"text": item_text(self.data.item(key))})
            self.assertNotIn(b"mock-A", payload)
            self.assertNotIn(b"synthetic fixture", payload)
        self.assertEqual(run["excluded"]["dye-a"], "provider_transfer_denied")
        self.assertEqual(run["excluded"]["clock-b"], "unknown_outcome")
        self.assertEqual(run["excluded"]["move-a"], "not_attempted")
        self.assertEqual(run["counts"]["valid_spans"], [1, 1])
        for field in ("partial", "completed_empty", "failed", "all_abstentions"):
            self.assertEqual(run["counts"][field], [1, 4])
        replay = evaluate(self.root, **self.inputs, saved=out, reviews=reviews)
        self.assertEqual(replay["saved"]["run_id"], run["run_id"])
        self.assertEqual(replay["saved"]["excluded"], run["excluded"])
        repeated = evaluate(self.root, **self.inputs, saved=self.save("replay", replay), saved_run="saved")
        self.assertEqual(repeated["saved"]["excluded"], run["excluded"])
        self.assertEqual(repeated["saved"]["run_id"], run["run_id"])
        comparison = replay["review_comparison"]
        self.assertEqual(len(comparison["disagreements"]), 1)
        paired = comparison["paired"]
        self.assertEqual(len(paired["rows"]), 5)
        self.assertEqual(len(paired["unmatched_rows"]), 3)
        self.assertEqual(paired["unmatched_ids"], ["clock-b", "dye-a"])
        for method in paired["runs"].values():
            self.assertEqual(method["judgments"], 5)
            self.assertEqual(method["by_category"]["treatment"]["counts"]["failed"], [0, 0])
        counts = paired["runs"]["saved"]["counts"]
        self.assertEqual(counts["positive_category_detected"], [1, 2])
        self.assertEqual(counts["partial"], [2, 5])
        self.assertEqual(counts["failed"], [1, 5])
        self.assertEqual(counts["benign_clear"], [1, 2])
        self.assertEqual(self.post.call_count, 5)
