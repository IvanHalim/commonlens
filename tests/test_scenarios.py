"""Development examples exercise behavior and known limits, never reader outcomes."""

import json
import unittest
from dataclasses import replace
from pathlib import Path

from commonlens.data import load_dataset
from commonlens.inspection import inspect_item, validate_assessment
from commonlens.models import Options
from commonlens.ranking import Engine, bridge_score
from scripts.evaluate_scenarios import BENIGN, FRAGMENTS, POSITIVES, feed_scenarios, inspection_scenarios

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class FeedCases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_dataset(EXAMPLES / "reading_room.json")
        cls.runs = feed_scenarios(cls.data)
        cls.items = {item.id: item for item in cls.data.items}

    def test_multiple_publishers_one_text_and_one_position(self):
        pool = self.runs["default"]["metrics"]["eligible"]
        self.assertEqual(pool["count"], 10)
        copies = pool["duplicates"][0]
        self.assertCountEqual(copies, ["annex", "bulletin", "register"])
        self.assertEqual(len({self.items[key].source for key in copies}), 3)
        self.assertEqual({self.items[key].source_family for key in copies}, {"River Desk"})
        self.assertNotIn("digest", copies)
        self.assertEqual(self.items["digest"].viewpoint, self.items["register"].viewpoint)
        self.assertEqual(self.runs["relevance"]["metrics"]["selected"]["repeated"], 2)
        self.assertEqual(self.runs["default"]["metrics"]["selected"]["repeated"], 1)

    def test_shortfall_does_not_admit_unrelated_material(self):
        case = self.runs["narrow"]
        m = case["metrics"]
        self.assertEqual((m["candidate_count"], m["count"], m["shortfall"]), (5, 3, 1))
        self.assertEqual((m["unique_perspectives"], m["available_perspectives"]), (1, 1))
        self.assertEqual(m["selected"]["families"], {"River Desk": 3})
        self.assertNotIn("orchard", case["order"])
        narrow_default = self.runs["narrow_default"]
        self.assertEqual(narrow_default["metrics"]["shortfall"], 0)
        self.assertEqual(narrow_default["metrics"]["eligible"], m["eligible"])
        self.assertEqual(narrow_default["order"], case["reference"])
        self.assertEqual(narrow_default["dataset_fingerprint"], case["dataset_fingerprint"])

    def test_only_approval_weight_changes_in_sweep(self):
        default = self.runs["default"]
        for name, weight, rank in (
            ("approval_0", 0, 3),
            ("default", 0.10, 3),
            ("approval_15", 0.15, 3),
            ("approval_20", 0.20, None),
            ("approval_100", 1, None),
        ):
            with self.subTest(name=name):
                row = self.runs[name]
                self.assertEqual(row["dataset_fingerprint"], self.data.fingerprint())
                request = default["request"]
                self.assertEqual(
                    row["request"], {**request, "options": {**request["options"], "bridge_weight": weight}}
                )
                self.assertEqual(row["metrics"]["eligible"], default["metrics"]["eligible"])
                self.assertEqual(row["evening_rank"], rank)
                if rank is None:
                    self.assertNotIn("evening", row["order"])
                    self.assertEqual(row["metrics"]["selected"]["repeated"], 2)
                else:
                    self.assertEqual(row["order"][rank - 1], "evening")

    def test_edits_reconstruct_each_input_and_identify_the_reference(self):
        datasets = {"default": self.data}
        for name, row in self.runs.items():
            with self.subTest(name=name):
                source = datasets[row["reference_run"]]
                self.assertEqual(row["reference_fingerprint"], source.fingerprint())
                self.assertEqual(row["reference"], self.runs[row["reference_run"]]["order"])
                items = {item.id: item for item in source.items}
                for key in row["removed_ids"]:
                    del items[key]
                for edit in row["label_changes"]:
                    key, field = edit["id"], edit["field"]
                    self.assertEqual(getattr(items[key], field), edit["before"])
                    items[key] = replace(items[key], **{field: edit["after"]})
                datasets[name] = replace(source, items=tuple(items.values()))
                self.assertEqual(row["dataset_fingerprint"], datasets[name].fingerprint())

    def test_missing_labels_cluster_and_extreme_inputs_can_change_exposure(self):
        for name, field, keys, entry in (
            (
                "no_river_hostility",
                "hostility",
                {i.id for i in self.data.items if i.source == "River Post"},
                "memo",
            ),
            (
                "no_morning_quality",
                "quality",
                {i.id for i in self.data.items if i.viewpoint == "keep_mornings"},
                "rumor",
            ),
        ):
            row = self.runs[name]
            self.assertEqual({edit["id"] for edit in row["label_changes"]}, keys)
            self.assertEqual(row["metrics"]["eligible"]["missing"][field], len(keys))
            self.assertEqual(row["metrics"]["selected"]["missing"][field], 1)
            self.assertNotIn(entry, row["reference"])
            self.assertEqual(row["order"][-1], entry)
        self.assertEqual(self.runs["inflate_rumor"]["order"], self.runs["explore_90"]["order"])
        self.assertNotIn("anger", self.runs["penalize_anger"]["order"])
        self.assertIn("anger", self.runs["default"]["order"])

    def test_agreement_and_low_approval_do_not_disqualify(self):
        order = self.runs["default"]["order"]
        self.assertTrue({"bulletin", "annex", "evening", "anger"} <= set(order))
        self.assertNotIn("rumor", order)
        self.assertIn("rumor", self.runs["explore_90"]["order"])
        approval, coverage = bridge_score(self.items["evening"], self.data.metadata["rating_groups"])
        self.assertEqual((approval, coverage), (0.05, 1.0))
        self.assertNotIn("evening", self.runs["approval_100"]["order"])
        self.assertNotIn("evening", self.runs["explore_0"]["order"])

    def test_label_dependence_and_distinct_effect_of_penalty(self):
        for key in ("no_quality", "no_view"):
            self.assertNotIn("evening", self.runs[key]["order"])
        for key in ("no_hostility", "penalty_0"):
            self.assertIn("memo", self.runs[key]["order"])
            self.assertIn("anger", self.runs[key]["order"])
        self.assertNotIn("memo", self.runs["default"]["order"])
        self.assertEqual(self.runs["no_hostility"]["metrics"]["hostility_annotation_coverage"], 3 / 4)
        self.assertEqual(self.runs["penalty_0"]["metrics"]["hostility_annotation_coverage"], 1)

    def test_no_direct_tone_penalty_with_lexical_terms_held_fixed(self):
        # Disable query similarity and novelty before changing words.
        angry = self.items["anger"]
        calm = replace(
            angry,
            id="calm",
            title="Pay for all scheduled time",
            body=angry.body.removeprefix("I am furious! "),
        )
        pair = replace(self.data, items=(angry, calm))
        ranked, _ = Engine(pair).rank(
            "commonlens", pair.profiles[0], query="", options=Options(exploration=0)
        )
        self.assertEqual(ranked[0].components, ranked[1].components)
        self.assertEqual(ranked[0].components["hostility"], 0)
        self.assertEqual(inspect_item(angry)["findings"], [])
        for key, category in [("memo", "treatment"), ("loyalty", "choice")]:
            self.assertEqual(inspect_item(self.items[key])["findings"][0]["category"], category)


class InspectionCases(unittest.TestCase):
    def test_authored_contrast_is_a_separate_import(self):
        data = load_dataset(EXAMPLES / "reasoning.json")
        item = next(x for x in data.items if x.id == "roll")
        original = json.loads((EXAMPLES / "roll.assessment.json").read_text(encoding="utf-8"))
        report = validate_assessment(item, original)
        self.assertEqual(report["provenance"]["analyzer"], "authored")
        self.assertEqual(report["findings"][0]["status"], "tentative")
        first, second = report["findings"][0]["spans"]
        self.assertIn(first["quote"], item.body.split("\n\n")[0])
        self.assertIn(second["quote"], item.body.split("\n\n")[1])
        self.assertEqual(inspect_item(item)["findings"], [])

    def test_development_labels_and_exact_spans(self):
        data = load_dataset(EXAMPLES / "reasoning.json")
        report = inspection_scenarios(data)
        self.assertCountEqual(report["assessments"], [*BENIGN, *FRAGMENTS, *POSITIVES])
        self.assertEqual(report["missed"], ["roll"])  # Indirect membership condition.
        for item in data.items:
            with self.subTest(case=item.id):
                assessment = report["assessments"][item.id]
                self.assertEqual(validate_assessment(item, assessment), assessment)
                if item.id in (*FRAGMENTS, "negation", "counterspeech"):
                    self.assertEqual(assessment["status"], "insufficient_context")
                else:
                    self.assertEqual(assessment["status"], "completed")
                if item.id in POSITIVES and item.id != "roll":
                    self.assertEqual([f["category"] for f in assessment["findings"]], [POSITIVES[item.id]])
                else:
                    self.assertEqual(assessment["findings"], [])
        self.assertEqual(report["counts"]["positive_category_detected"], [4, 5])
        self.assertEqual(report["counts"]["valid_spans"], [4, 4])
        self.assertEqual(report["counts"]["all_abstentions"], [5, 13])
