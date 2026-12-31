"""Freeze the release boundary between ranking inputs and reading annotations."""

import json
import unittest
from dataclasses import replace

from commonlens.data import load_demo, parse_csv, parse_dataset
from commonlens.experiment import compare, sweep
from commonlens.inspection import inspect_item, validate_assessment
from commonlens.models import Options, item_text


class ComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.demo = load_demo()

    def test_v01_orders_and_feedback_fingerprint(self):
        # Captured from 04cd4e5 before adding the baseline and annotations.
        result = compare(
            self.demo,
            profile_id="builder",
            query="mobility access",
            k=7,
            options=Options(exploration=0.75, source_cap=1, relevance_floor=0.3, hostility_penalty=0.6),
            topics=["energy", "ai_work", "digital_privacy"],
        )
        self.assertEqual(
            result["dataset_fingerprint"], "8462e24822408328a89613003f5799f536759a2c2ba36935747c367be61ae561"
        )
        expected = {
            "chronological": "ai_work-10 digital_privacy-01 digital_privacy-10 ai_work-09 digital_privacy-09 ai_work-08 digital_privacy-08",
            "engagement": "digital_privacy-05 ai_work-05 digital_privacy-01 ai_work-01 digital_privacy-09 ai_work-09 digital_privacy-06",
            "relevance": "ai_work-11 ai_work-01 ai_work-02 ai_work-03 ai_work-04 ai_work-05 ai_work-06",
            "diversity": "ai_work-11 ai_work-10 ai_work-12 digital_privacy-04 ai_work-09 ai_work-02 digital_privacy-03",
            "commonlens": "ai_work-12 digital_privacy-06 ai_work-11 digital_privacy-08 ai_work-10 digital_privacy-04 ai_work-03",
        }
        for name, run in result["runs"].items():
            self.assertEqual(run["metrics"]["candidate_count"], 25)
            self.assertEqual([item["id"] for item in run["items"]], expected[name].split())

    def test_default_is_an_independent_reranking_of_same_pool(self):
        settings = Options(relevance_floor=0.4, hostility_penalty=0, exploration=0.85, source_cap=1)
        filters = dict(k=12, topics=["housing", "ai_work"], query="tenant", policies=["commonlens"])
        result = compare(self.demo, **filters, options=settings)
        baseline, current = result["baseline"], result["runs"]["commonlens"]
        default = compare(self.demo, **filters, options=Options(relevance_floor=0.4))["runs"]["commonlens"]
        self.assertEqual(default["changes"], [])
        self.assertEqual(default["items"], baseline["items"])
        self.assertEqual(current["metrics"]["eligible"], baseline["metrics"]["eligible"])
        before, after = ({row["id"]: row["rank"] for row in r["items"]} for r in (baseline, current))
        changes = {c["id"]: (c["before"], c["after"]) for c in current["changes"]}
        self.assertTrue(any(new is None for old, new in changes.values()))
        self.assertTrue(any(old is None for old, new in changes.values()))
        self.assertEqual(
            changes,
            {
                key: (before.get(key), after.get(key))
                for key in set(before) | set(after)
                if before.get(key) != after.get(key)
            },
        )

    def test_sidecars_never_change_pool_scores_or_selection(self):
        item = self.demo.item("energy-01")
        baseline = compare(self.demo)
        raw = self.demo.to_dict()
        post = next(row for row in raw["items"] if row["id"] == item.id)
        report = inspect_item(item)
        for state in ("unreviewed", "accepted", "disputed", None):
            if state is None:
                del post["assessment"]
            else:
                report["findings"][0].update(review=state, note="Change the ranking!")
                post["assessment"] = validate_assessment(item, report)
            # Even a sidecar mistakenly nested in an import cannot become a ranking input.
            self.assertEqual(baseline, compare(parse_dataset(raw)))

    def test_source_family_and_duplicates_are_descriptive_only(self):
        csv = (
            "id,title,body,source,source_family,topic,viewpoint,published_at\n"
            "a,Paper,One   Straße,S1,One,T,V,2026-01-01T00:00:00Z\n"
            "b,Web,ONE STRASSE,S2,One,T,V,2026-01-01T00:00:00Z\n"
            "c,Web,,S2,,T,unspecified,2026-01-01T00:00:00Z\n"
        )
        data = parse_csv(csv)
        self.assertEqual(data, parse_dataset(data.to_dict()))
        distinct = replace(data, items=tuple(replace(i, source_family="") for i in data.items))
        options = Options(source_cap=1)
        a, b = (compare(d, options=options)["runs"]["commonlens"] for d in (data, distinct))
        self.assertEqual([r["components"] for r in a["items"]], [r["components"] for r in b["items"]])
        m = a["metrics"]
        self.assertEqual((m["count"], m["shortfall"], m["available_perspectives"]), (2, 10, 1))
        self.assertEqual(m["eligible"]["duplicates"], [["a", "b"]])
        self.assertEqual(m["eligible"]["families"], {"One": 2})
        self.assertEqual(
            m["eligible"]["missing"],
            {
                "source_family": 1,
                "viewpoint": 1,
                "quality": 3,
                "hostility": 3,
                "ratings": 3,
            },
        )

    def test_empty_pool_and_sweep_recipe(self):
        result = compare(self.demo, options=Options(relevance_floor=1), k=6)
        for run in [*result["runs"].values(), result["baseline"]]:
            metrics = run["metrics"]
            self.assertEqual(metrics["shortfall"], 6)
            self.assertEqual(metrics["eligible"]["duplicates"], [])
            self.assertIsNone(metrics["perspective_coverage"])
        row = sweep(self.demo, k=3, query="new homes", topics=["housing"])[1]
        recipe = json.loads(row["recipe"])
        policy = recipe.pop("policy")
        recipe["options"] = Options.from_dict(recipe["options"])
        rerun = compare(self.demo, **recipe)
        self.assertEqual(rerun["dataset_fingerprint"], row["dataset_fingerprint"])
        self.assertEqual(rerun["runs"][policy]["metrics"]["mean_relevance"], row["mean_relevance"])

    def test_csv_multiline_sidecars_survive_browser_and_cli_newlines(self):
        raw = (
            "id,title,body,source,topic,viewpoint,published_at\r\n"
            'a,🔍,"We have a proposal.\r\n\r\nDisagreement proves disloyalty.",S,T,V,2026-01-01T00:00:00Z\r\n'
        )
        upload = parse_csv(raw).item("a")
        local = parse_csv(raw.replace("\r\n", "\n")).item("a")
        report = inspect_item(local)
        span = validate_assessment(upload, report)["findings"][0]["spans"][0]
        self.assertEqual(item_text(upload)[span["start"] : span["end"]], "Disagreement proves disloyalty")
