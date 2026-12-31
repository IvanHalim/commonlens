"""Offline release checks. No source downloads, human responses or provider calls."""

import json
import unittest
from pathlib import Path
from unittest.mock import patch

from commonlens.data import load_dataset
from scripts.inspection_evaluation import evaluate
from scripts.verify_public import DATASET, MANIFEST, excerpt, verify

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class PublicSample(unittest.TestCase):
    def test_visible_text_and_paragraph_boundaries(self):
        html = (
            "<h2>Introduction</h2><p> A\u00a0 <a href='x'>link</a> &amp; a<br>line.</p>"
            "<p>Not <em>deleted</em>.</p><ul><li><p>Excluded</p></li></ul>"
            "<p>More</p><h2>Limit</h2><p>Last</p>"
        )
        self.assertEqual(excerpt(html, "p 1-2 of 5"), "A link & a line.\n\nNot deleted.")
        self.assertEqual(excerpt(html, "p 4-4 of 5"), "More")
        for bounds in ("p 3-3 of 5", "p 4-5 of 5", "p 2-1 of 5", "p 1-2 of 6", "p 0-1 of 5"):
            with self.subTest(bounds=bounds), self.assertRaises(ValueError):
                excerpt(html, bounds)

    @patch("subprocess.check_output", side_effect=AssertionError("No acquisitions in CI"))
    def test_frozen_sample(self, _):
        self.assertEqual(verify(EXAMPLES), (32, 0))
        corpus = load_dataset(EXAMPLES / "public_reading.json")
        for item in corpus.items:
            self.assertIsNone(item.quality)
            self.assertIsNone(item.hostility)
            self.assertFalse(item.ratings)
            self.assertEqual(item.viewpoint, "unspecified")
            self.assertTrue(item.url.startswith("https://www.gov.uk/"))
        self.assertEqual({i.source_family for i in corpus.items}, {"GOV.UK"})

    @patch("commonlens.provider._post", side_effect=AssertionError("No inference in CI"))
    def test_archived_empty_scans_do_not_imply_answers(self, _):
        archive = EXAMPLES / "results" / "public_offline.json"
        study = json.loads(archive.read_text("utf-8"))["evaluation"]
        replay = evaluate(
            EXAMPLES,
            corpus=EXAMPLES / "public_reading.json",
            manifest=EXAMPLES / "public_manifest.json",
            saved=archive,
            saved_run="offline",
            max_requests=32,
        )
        self.assertEqual(study["dataset_fingerprint"], DATASET)
        self.assertEqual(study["manifest_fingerprint"], MANIFEST)
        self.assertEqual(study["manifest"], replay["manifest"])
        self.assertEqual(study["contextual_plan"], replay["contextual_plan"])
        self.assertIsNone(study["contextual_plan"]["destination"])
        self.assertNotIn("contextual", study)
        self.assertNotIn("reviews", study)
        self.assertEqual(study["review_coverage"]["judgments"], 0)
        for field in ("review_comparison", "reference_metrics", "finding_quality"):
            self.assertIsNone(study[field])
        sample = study["composition"]
        self.assertEqual(sample, replay["composition"])
        self.assertEqual(sample["unique_texts"], 32)
        self.assertEqual(sample["documents"], 16)
        self.assertEqual(sample["sources"], 13)
        self.assertEqual(sample["contexts"], 4)
        self.assertEqual(set(sample["document_counts"].values()), {2})
        self.assertFalse(any(sample["rights_exclusions"].values()))
        archived = study["offline"]
        self.assertEqual(archived["run_id"], replay["saved"]["run_id"])
        self.assertEqual(archived["counts"]["completed_empty"], [32, 32])
        self.assertEqual(archived["counts"]["valid_spans"], [0, 0])
        self.assertEqual(archived["findings"], 0)
        for name in ("offline", "saved"):
            method = replay[name]
            for field in ("counts", "by_category", "by_family", "by_context", "excluded"):
                self.assertEqual(method[field], archived[field])
            for key, assessment in archived["assessments"].items():
                current = method["assessments"][key]
                self.assertEqual({**current, "version": assessment["version"]}, assessment)
