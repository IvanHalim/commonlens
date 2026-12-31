"""The readers in reading_reviews.json are fabricated fixtures for comparison mechanics."""

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from commonlens.data import load_dataset
from scripts.inspection_evaluation import evaluate, load_reviews
from scripts.review_comparison import compare_reviews

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
INPUTS = {"corpus": EXAMPLES / "reading_cases.json", "manifest": EXAMPLES / "reading_manifest.json"}
REVIEWS = EXAMPLES / "reading_reviews.json"


class ReviewComparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = evaluate(EXAMPLES, reviews=REVIEWS, **INPUTS)
        cls.comparison = cls.result["review_comparison"]
        cls.offline = cls.comparison["runs"]["offline"]

    def test_fabricated_readings_are_separate_sparse_and_disagree(self):
        self.assertEqual(self.result["offline"], evaluate(EXAMPLES, **INPUTS)["offline"])
        self.assertEqual(self.result["manifest"]["review_status"], "unreviewed")
        self.assertTrue(self.result["reviews"]["source"].startswith("Fabricated"))
        self.assertEqual(self.result["reviews"]["status"], "external_unverified")
        self.assertEqual(self.comparison["judgments"], 9)
        self.assertEqual(self.comparison["unique_texts"], 6)
        self.assertEqual(len(self.comparison["unreviewed_ids"]), 14)
        self.assertIn("clock-a", self.comparison["unreviewed_ids"])
        differences = {(d["id"], d["category"]): d["expectations"] for d in self.comparison["disagreements"]}
        self.assertEqual(
            differences,
            {
                ("queue-a", "treatment"): {"fixture-A": "positive", "fixture-B": "uncertain"},
                ("sound-b", "treatment"): {"fixture-A": "benign", "fixture-B": "positive"},
            },
        )
        self.assertEqual(self.offline["by_reviewer"]["fixture-A"]["judgments"], 5)
        self.assertEqual(self.offline["by_reviewer"]["fixture-B"]["judgments"], 4)
        self.assertEqual(self.offline["by_category"]["treatment"]["unique_texts"], 2)
        self.assertEqual(self.offline["by_category"]["treatment"]["judgments"], 4)

    def test_other_category_neither_flags_support_nor_leaves_the_whole_report_empty(self):
        cases = [row for row in self.offline["cases"] if row["id"] == "queue-a"]
        finding = self.result["offline"]["assessments"]["queue-a"]["findings"][0]
        self.assertEqual(finding["category"], "treatment")
        self.assertEqual(len(cases), 3)
        for row in cases:
            self.assertEqual(
                row["matching_findings"], [finding["id"]] if row["category"] == "treatment" else []
            )
        support = self.offline["by_category"]["support"]["counts"]
        self.assertEqual(support["benign_flagged"], [0, 1])
        self.assertEqual(support["benign_clear"], [1, 1])
        self.assertEqual(support["benign_empty"], [0, 1])
        self.assertEqual(self.offline["counts"]["uncertain_flagged"], [1, 1])
        self.assertEqual(self.offline["counts"]["benign_abstentions"], [1, 4])
        self.assertEqual(self.offline["counts"]["benign_clear"], [3, 4])

    def test_paired_reviews_use_the_same_attempts_and_surface_omissions(self):
        # Test-only saved sidecars exercise status accounting, without a model call.
        source = self.result["offline"]["assessments"]
        subset = {
            "queue-a": {**source["queue-a"], "status": "partial"},
            "kiln-a": {**source["kiln-a"], "status": "failed"},
            "kiln-b": {**source["kiln-b"], "status": "failed"},
            "move-b": {**source["move-b"], "status": "not_analyzed"},
            "clock-a": source["clock-a"],  # Unreviewed, even though both runs attempted it.
        }
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "mock.json"
            path.write_text(json.dumps({"assessments": subset}), encoding="utf-8")
            result = evaluate(EXAMPLES, reviews=REVIEWS, saved=path, **INPUTS)
        comparison = result["review_comparison"]
        paired = comparison["paired"]
        self.assertEqual(paired["ids"], ["kiln-a", "kiln-b", "queue-a"])
        self.assertEqual(paired["unmatched_ids"], ["grant-a", "move-b", "sound-b"])
        for run in paired["runs"].values():
            self.assertEqual((run["judgments"], run["unique_texts"]), (5, 3))
            self.assertEqual(run["counts"]["positive_category_detected"], [1, 2])
        counts = paired["runs"]["saved"]["counts"]
        self.assertEqual(counts["partial"], [3, 5])
        self.assertEqual(counts["failed"], [2, 5])
        self.assertEqual(counts["benign_failed"], [1, 2])
        self.assertEqual(counts["benign_clear"], [0, 2])
        self.assertEqual(paired["runs"]["offline"]["counts"]["benign_clear"], [2, 2])
        excluded = {r["id"]: r["excluded"] for r in comparison["runs"]["saved"]["cases"] if r["excluded"]}
        self.assertEqual(excluded, {"grant-a": "not_saved", "sound-b": "not_saved", "move-b": "not_analyzed"})

    def test_out_of_scope_reading_excludes_only_that_question(self):
        cases = self.result["manifest"]["cases"]
        judgments = [j for j in self.result["reviews"]["judgments"] if j["id"] == "queue-a"]
        rows = [{**j, "expectation": "out_of_scope"} if j["category"] == "support" else j for j in judgments]
        result = compare_reviews(cases, rows, {"offline": self.result["offline"]})
        run = result["runs"]["offline"]
        self.assertEqual(run["judgments"], 2)
        self.assertEqual(run["by_category"]["support"]["counts"]["completed_empty"], [0, 0])
        self.assertEqual(run["counts"]["positive_category_detected"], [1, 1])
        self.assertTrue(any(r["excluded"] == "judgment_out_of_scope" for r in run["cases"]))

    def test_identical_text_across_ids_is_one_text_but_two_readings(self):
        original = self.result["reviews"]["judgments"][0]
        duplicate = {**original, "id": "copy", "expectation": "benign"}
        item = self.result["offline"]["assessments"][original["id"]]
        run = {"assessments": {original["id"]: item, "copy": {**item, "item_id": "copy"}}, "excluded": {}}
        result = compare_reviews([original, duplicate], [original, duplicate], {"sample": run})
        self.assertEqual(result["runs"]["sample"]["judgments"], 2)
        self.assertEqual(result["runs"]["sample"]["unique_texts"], 1)
        self.assertEqual(result["runs"]["sample"]["counts"]["benign_flagged"], [1, 1])
        self.assertEqual(result["disagreements"], [])  # Distinct IDs are never joined by wording alone.

    def test_same_id_with_changed_text_requires_new_judgments(self):
        data = load_dataset(INPUTS["corpus"])
        items = tuple(
            replace(x, body=x.body + " More context.") if x.id == "queue-a" else x for x in data.items
        )
        with self.assertRaisesRegex(ValueError, "stale"):
            load_reviews(replace(data, items=items), REVIEWS)
