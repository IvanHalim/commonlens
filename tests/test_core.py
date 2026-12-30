"""Behavioral regression tests for data, ranking and evaluation contracts."""

import copy
import math
import unittest
from dataclasses import replace

from commonlens.data import json_loads, load_demo, parse_csv, parse_dataset
from commonlens.experiment import compare, sweep
from commonlens.metrics import evaluate
from commonlens.models import Item, Options, Rating
from commonlens.ranking import POLICIES, Engine, RankedItem, bridge_score
from commonlens.simulation import simulate
from commonlens.text import Tfidf, cosine, tokenize


class DataTests(unittest.TestCase):
    def setUp(self):
        self.demo = load_demo()

    def test_demo_is_fictional_and_balanced_across_topics(self):
        self.assertEqual(self.demo.metadata["kind"], "synthetic")
        self.assertEqual(len(self.demo.items), 60)
        for topic in self.demo.topics:
            items = [x for x in self.demo.items if x.topic == topic]
            self.assertEqual(len(items), 12)
            self.assertEqual(len({x.viewpoint for x in items}), 3)
            # Hostility occurs in each viewpoint, not only in an opposing camp.
            for view in {x.viewpoint for x in items}:
                examples = [x for x in items if x.viewpoint == view]
                self.assertTrue(any(x.hostility > 0.8 for x in examples))
                self.assertTrue(any(x.hostility < 0.2 for x in examples))

    def test_roundtrip_keeps_all_annotations(self):
        self.assertEqual(parse_dataset(self.demo.to_dict()).to_dict(), self.demo.to_dict())

    def test_rejects_nonfinite_and_out_of_range_annotations(self):
        for value in (float("nan"), float("inf"), -0.1, 1.1, True, "0.4"):
            item = self.demo.items[0].to_dict()
            item["quality"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                Item.from_dict(item)

    def test_missing_annotations_are_unknown(self):
        item = self.demo.items[0].to_dict()
        for key in ("quality", "hostility", "ratings", "viewpoint"):
            item.pop(key)
        loaded = Item.from_dict(item)
        self.assertIsNone(loaded.quality)
        self.assertIsNone(loaded.hostility)
        self.assertEqual(loaded.viewpoint, "unspecified")
        self.assertEqual(loaded.ratings, {})

    def test_duplicate_ids_and_unknown_groups_fail(self):
        raw = self.demo.to_dict()
        raw["items"].append(copy.deepcopy(raw["items"][0]))
        with self.assertRaisesRegex(ValueError, "unique"):
            parse_dataset(raw)
        raw = self.demo.to_dict()
        raw["dataset"]["rating_groups"] = ["unrelated"]
        with self.assertRaisesRegex(ValueError, "missing"):
            parse_dataset(raw)

    def test_timestamp_requires_timezone(self):
        raw = self.demo.items[0].to_dict()
        raw["published_at"] = "2026-01-01T12:00:00"
        with self.assertRaisesRegex(ValueError, "timezone"):
            Item.from_dict(raw)

    def test_unsafe_url_is_rejected(self):
        raw = self.demo.items[0].to_dict()
        raw["url"] = "javascript:alert(1)"
        with self.assertRaises(ValueError):
            Item.from_dict(raw)

    def test_json_nan_is_rejected(self):
        with self.assertRaises(ValueError):
            json_loads('{"score": NaN}')

    def test_csv_parses_quoted_fields_and_missing_scores(self):
        text = 'id,title,body,source,topic,viewpoint,published_at,quality\nx,"A title, with a comma",Body,Source,topic,view,2026-01-01T00:00:00Z,\n'
        data = parse_csv(text)
        self.assertEqual(data.items[0].title, "A title, with a comma")
        self.assertIsNone(data.items[0].quality)
        self.assertEqual(data.profiles[0].interests, {"topic": 1.0})

    def test_invalid_csv_and_options_are_actionable(self):
        with self.assertRaisesRegex(ValueError, "columns"):
            parse_csv("id,title\na,b\n")
        for payload in (
            {"exploration": 1.1},
            {"source_cap": -1},
            {"min_ratings": 0},
            {"source_cap": True},
            {"unexpected": 1},
        ):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                Options.from_dict(payload)


class TextTests(unittest.TestCase):
    def test_normalization_and_identity(self):
        model = Tfidf(["bus lane bus", "housing rent", "bus lane bus"])
        self.assertAlmostEqual(cosine(model.vectors[0], model.vectors[2]), 1)
        self.assertEqual(cosine(model.vectors[0], model.vectors[1]), 0)
        self.assertAlmostEqual(sum(v * v for v in model.vectors[0].values()), 1)

    def test_empty_and_unknown_queries_are_safe(self):
        model = Tfidf(["the and", "bus"])
        self.assertEqual(model.vectors[0], {})
        self.assertEqual(model.transform("unseenword"), {})
        self.assertEqual(cosine({}, {}), 0)

    def test_unicode_tokens_are_supported(self):
        self.assertIn("perumahan", tokenize("Perumahan dan transportasi"))
        self.assertIn("café", tokenize("Café access"))


class RankingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dataset = load_demo()
        cls.engine = Engine(cls.dataset)
        cls.profile = cls.dataset.profiles[0]

    def test_all_policies_share_candidates_and_have_no_duplicates(self):
        pools = []
        for policy in POLICIES:
            ranked, pool = self.engine.rank(policy, self.profile, topics=["ai_work"])
            self.assertEqual(len({r.item.id for r in ranked}), len(ranked))
            self.assertTrue(all(x.item.topic == "ai_work" for x in ranked))
            pools.append({x.id for x in pool})
        self.assertTrue(all(pool == pools[0] for pool in pools))

    def test_neutral_commonlens_and_mmr_match_relevance(self):
        options = Options(
            exploration=0, evidence_weight=0, hostility_penalty=0, bridge_weight=0, source_cap=0
        )
        expected, _ = self.engine.rank("relevance", self.profile, options=options)
        for policy in ("diversity", "commonlens"):
            actual, _ = self.engine.rank(policy, self.profile, options=options)
            self.assertEqual([x.item.id for x in expected], [x.item.id for x in actual])

    def test_source_cap_is_strict_and_reported(self):
        dataset = replace(
            self.dataset, items=tuple(replace(x, source="Only source") for x in self.dataset.items)
        )
        result = compare(dataset, k=12, options=Options(source_cap=2))
        self.assertEqual(len(result["runs"]["commonlens"]["items"]), 2)
        self.assertEqual(len(result["runs"]["relevance"]["items"]), 12)
        self.assertTrue(any("source cap" in x for x in result["warnings"]))

    def test_score_explanations_sum_to_actual_selection_score(self):
        for policy in ("commonlens", "diversity"):
            ranked, _ = self.engine.rank(policy, self.profile)
            for row in ranked:
                self.assertAlmostEqual(sum(row.components.values()), row.score)

    def test_ranking_is_deterministic_and_order_independent(self):
        reversed_dataset = replace(self.dataset, items=tuple(reversed(self.dataset.items)))
        engine = Engine(reversed_dataset)
        for policy in POLICIES:
            first, _ = self.engine.rank(policy, self.profile)
            second, _ = engine.rank(policy, self.profile)
            self.assertEqual([r.item.id for r in first], [r.item.id for r in second])

    def test_hostility_penalty_can_change_order_without_viewpoint_change(self):
        original = self.dataset.items[0]
        a = replace(original, id="a", title="same words", body="same text", hostility=0.9, quality=None)
        b = replace(a, id="b", hostility=0.1)
        dataset = replace(self.dataset, items=(a, b))
        options = Options(
            exploration=0, evidence_weight=0, bridge_weight=0, hostility_penalty=1, source_cap=0
        )
        result, _ = Engine(dataset).rank("commonlens", self.profile, options=options)
        self.assertEqual([x.item.id for x in result], ["b", "a"])
        self.assertEqual(a.viewpoint, b.viewpoint)

    def test_missing_perspective_does_not_get_a_novelty_bonus(self):
        dataset = replace(self.dataset, items=(replace(self.dataset.items[0], viewpoint="unspecified"),))
        result, _ = Engine(dataset).rank("commonlens", self.profile)
        self.assertEqual(result[0].components["perspective_novelty"], 0)

    def test_empty_pool_returns_missing_means(self):
        result = compare(self.dataset, options=Options(relevance_floor=1))
        for run in result["runs"].values():
            self.assertEqual(run["items"], [])
            self.assertIsNone(run["metrics"]["mean_relevance"])
            self.assertIsNone(run["metrics"]["mean_hostility"])

    def test_invalid_policy_topic_and_k_fail(self):
        for kwargs in (
            {"policy": "unknown"},
            {"policy": "relevance", "k": 0},
            {"policy": "relevance", "k": True},
            {"policy": "relevance", "topics": ["unknown"]},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.engine.rank(profile=self.profile, **kwargs)

    def test_comparison_fingerprint_tracks_content(self):
        first = compare(self.dataset)
        altered = replace(
            self.dataset, items=(replace(self.dataset.items[0], body="Changed"), *self.dataset.items[1:])
        )
        self.assertNotEqual(first["dataset_fingerprint"], compare(altered)["dataset_fingerprint"])
        self.assertEqual(first, compare(self.dataset))

    def test_sweep_respects_topic_filter(self):
        rows = sweep(self.dataset, k=6, topics=["housing"], query="tenant")
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(row["unique_topics"] == 1 for row in rows))
        self.assertTrue(all(row["candidate_count"] == 12 for row in rows))


class MetricsTests(unittest.TestCase):
    def test_known_hhi_and_annotation_coverage(self):
        demo = load_demo()
        a = replace(demo.items[0], id="a", source="A", quality=None, hostility=None)
        b = replace(a, id="b", source="B", quality=0.8, hostility=0.2)
        dataset = replace(demo, items=(a, b))
        engine = Engine(dataset)
        ranked = [RankedItem(x, 0, 0.5, {}, []) for x in (a, b)]
        metrics = evaluate(engine, ranked, list(dataset.items), Options())
        self.assertAlmostEqual(metrics["source_hhi"], 0.5)
        self.assertAlmostEqual(metrics["source_evenness"], 1)
        self.assertEqual(metrics["mean_quality"], 0.8)
        self.assertEqual(metrics["quality_annotation_coverage"], 0.5)
        self.assertEqual(metrics["mean_hostility"], 0.2)

    def test_bridge_needs_two_supported_groups_and_penalizes_missing_coverage(self):
        item = replace(load_demo().items[0], ratings={"a": Rating(0.9, 10), "b": Rating(0.6, 10)})
        score, coverage = bridge_score(item, ["a", "b", "c"])
        self.assertAlmostEqual(score, 0.4)
        self.assertAlmostEqual(coverage, 2 / 3)
        self.assertEqual(bridge_score(item, ["a"])[0], 0)
        self.assertEqual(bridge_score(item, ["a", "b"], min_ratings=11)[0], 0)


class SimulationTests(unittest.TestCase):
    def test_seeded_reproduction_and_probability_mass(self):
        dataset = load_demo()
        first = simulate(dataset, rounds=3, seed=7)
        self.assertEqual(first, simulate(dataset, rounds=3, seed=7))
        for trace in first["traces"].values():
            for row in trace:
                self.assertAlmostEqual(sum(row["interest_weights"].values()), 1)
                self.assertTrue(all(math.isfinite(v) for v in row["interest_weights"].values()))

    def test_zero_reinforcement_keeps_interests_fixed(self):
        result = simulate(load_demo(), rounds=4, reinforcement=0)
        for trace in result["traces"].values():
            self.assertTrue(all(row["interest_weights"] == trace[0]["interest_weights"] for row in trace))


if __name__ == "__main__":
    unittest.main()
