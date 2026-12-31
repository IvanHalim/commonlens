"""Reading files hold validated inputs and reader work. Scores and consent are transient."""

import json
import unittest
from copy import deepcopy
from unittest.mock import patch

from commonlens import __version__
from commonlens.data import load_demo, parse_dataset
from commonlens.experiment import compare
from commonlens.inspection import inspect_item
from commonlens.models import Options, item_text
from commonlens.session import (
    FORMAT,
    MAX_COLLECTION_BYTES,
    MAX_SESSION_BYTES,
    decode_session,
    passage_request,
    session_request,
    validate_session,
)

PASSAGE = {
    "title": "🐚 Les marées <img>",
    "body": "I can't meet this Friday.\n\nWe have to stand together. Disagreement proves disloyalty!",
    "topic": "shore",
    "source": "Community notice",
    "published_at": "2026-06-02T00:00:00Z",
    "url": "https://example.invalid/shore",
    "annotation_note": "Reader-supplied copy",
}


def add(dataset=None, include=True, **changes):
    return passage_request({"dataset": dataset, "include_topic": include, "passage": {**PASSAGE, **changes}})


def envelope():
    added = add()
    item_id = added["item_id"]
    data = parse_dataset(added["dataset"])
    report = inspect_item(data.item(item_id))
    report["findings"][0].update(review="disputed", note="Whose words? 🌊\nReview the transcript.")
    return {
        "format": FORMAT,
        "version": __version__,
        "schema_version": 1,
        "dataset": added["dataset"],
        "settings": {
            "profile_id": added["profile_id"],
            "query": "working together\nsea",
            "topics": ["shore"],
            "options": Options(exploration=0.65, source_cap=1).__dict__,
            "k": 4,
            "displayed": {"left": "baseline", "right": "diversity"},
        },
        "assessments": {item_id: report},
    }


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()


class ReadingSession(unittest.TestCase):
    def test_require_actual_source_date_text_and_explicit_first_interest(self):
        for change in (
            {"source": " "},
            {"body": ""},
            {"title": " "},
            {"published_at": ""},
            {"published_at": "2025-07-01"},
            {"topic": ""},
            {"url": "file:///private/"},
            {"quality": 1},
            {"consent": True},
            {"include": False},
            {"include": 1},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                add(**change)
        result = add()
        data = parse_dataset(result["dataset"])
        self.assertEqual(len(data.items), 1)
        self.assertEqual(data.profile(result["profile_id"]).interests, {"shore": 1})
        item = data.item(result["item_id"])
        for key, value in PASSAGE.items():
            self.assertEqual(getattr(item, key), value)
        self.assertEqual((item.viewpoint, item.ratings), ("unspecified", {}))
        self.assertEqual((item.quality, item.hostility, item.engagement), (None, None, None))

    def test_adding_topics_preserves_prior_items_profiles_and_disputes(self):
        session = envelope()
        original = deepcopy(session)
        second = add(session["dataset"], False, topic="coast", body="Another day along the coast.")
        self.assertIsNone(second["profile_id"])
        self.assertEqual(second["dataset"]["profiles"], original["dataset"]["profiles"])
        self.assertEqual(original, session)
        third = add(second["dataset"], True, topic="town")
        data = parse_dataset(third["dataset"])
        self.assertEqual(len(data.profiles), 2)
        self.assertEqual(data.profiles[0].to_dict(), original["dataset"]["profiles"][0])
        self.assertEqual(data.profile(third["profile_id"]).interests, {"shore": 1, "coast": 1, "town": 1})
        self.assertEqual(data.items[0].to_dict(), original["dataset"]["items"][0])
        self.assertNotEqual(data.fingerprint(), parse_dataset(original["dataset"]).fingerprint())
        session["dataset"] = third["dataset"]
        restored = session_request(session)
        self.assertEqual(restored["session"]["assessments"], original["assessments"])
        self.assertEqual(restored["comparison"]["baseline"]["metrics"]["candidate_count"], 1)
        demo = load_demo()
        mixed = add(demo.to_dict(), False)["dataset"]
        self.assertEqual(mixed["dataset"]["kind"], "imported")
        self.assertIn(demo.metadata["license"], mixed["dataset"]["license"])
        self.assertEqual(mixed["profiles"], demo.to_dict()["profiles"])

    def test_recompute_without_model_or_saved_scores_and_preserve_original_versions(self):
        saved = envelope()
        report = next(iter(saved["assessments"].values()))
        report.update(version="0.3.0")
        report["provenance"].update(analyzer="contextual", model="synthetic-test-v1", prompt_version="1")
        data = parse_dataset(saved["dataset"])
        span = report["findings"][0]["spans"][0]
        self.assertEqual(span["quote"], item_text(data.items[0])[span["start"] : span["end"]])
        with patch("commonlens.inspection.request_analysis", side_effect=AssertionError("No inference")):
            restored = session_request(decode_session(encode(saved)))
            without = session_request({**saved, "assessments": {}})
        self.assertEqual(restored["session"], saved)
        self.assertEqual(restored["comparison"], without["comparison"])
        self.assertEqual(
            restored["comparison"],
            compare(
                data,
                query=saved["settings"]["query"],
                k=4,
                options=Options(exploration=0.65, source_cap=1),
                topics=["shore"],
            ),
        )
        self.assertEqual(len(restored["comparison"]["runs"]), 5)

    def test_reject_wrong_formats_and_transient_state(self):
        valid = envelope()
        for change in (
            {"schema_version": 2},
            {"schema_version": True},
            {"version": ""},
            {"format": "dataset"},
            {"consent": True},
            {"provider": {"key": "test"}},
            {"runs": {}},
            {"feedback": []},
            {"assessments": []},
            {"assessments": {"missing": next(iter(valid["assessments"].values()))}},
        ):
            with self.subTest(change=change.keys()), self.assertRaises(ValueError):
                validate_session({**valid, **change})
        for invalid in (valid["dataset"], next(iter(valid["assessments"].values()))):
            with self.assertRaisesRegex(ValueError, "session file"):
                validate_session(invalid)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            decode_session(b'{"assessments":{"a":1,"a":2}}')

    def test_validate_all_assessments_and_nested_datasets(self):
        original = envelope()
        original["dataset"] = add(original["dataset"], False)["dataset"]
        item = parse_dataset(original["dataset"]).items[-1]
        original["assessments"][item.id] = inspect_item(item)
        for field in ("body", "topic", "id", "offset", "quote", "review", "rating", "extra"):
            saved = deepcopy(original)
            row = saved["dataset"]["items"][-1]
            finding = saved["assessments"][item.id]["findings"][0]
            if field in ("body", "topic", "id"):
                row[field] = "changed" if field != "topic" else ""
            elif field == "offset":
                finding["spans"][0]["start"] += 1
            elif field == "quote":
                finding["spans"][0]["quote"] = "changed"
            elif field == "review":
                finding["review"] = "verified"
            elif field == "rating":
                row["hostility"] = 2
            else:
                row["score"] = 1
            with self.subTest(field=field), self.assertRaises(ValueError):
                session_request(saved)

    def test_settings_must_round_trip_through_the_controls(self):
        saved = envelope()
        settings = saved["settings"]
        options = settings["options"]
        for change in (
            {"k": True},
            {"k": 7},
            {"profile_id": "unknown"},
            {"profile_id": ""},
            {"query": None},
            {"query": "x" * 1001},
            {"query": "a\rb"},
            {"topics": []},
            {"topics": ["unknown"]},
            {"topics": ["shore", "shore"]},
            {"topics": "shore"},
            {"displayed": {"left": "commonlens", "right": "baseline"}},
            {"displayed": {"left": "unknown", "right": "relevance"}},
            {"displayed": {}},
            {"options": None},
            {"options": {}},
            {"options": {**options, "source_cap": 101}},
            {"options": {**options, "min_ratings": 4}},
            {"options": {**options, "exploration": 0.123}},
            {"options": {**options, "bridge_weight": True}},
            {"run": []},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_session({**saved, "settings": {**settings, **change}})

    def test_utf8_file_boundary_and_collection_budget(self):
        session = envelope()
        raw = encode(session)
        self.assertGreater(len(raw), len(raw.decode()))
        self.assertEqual(decode_session(raw.ljust(MAX_SESSION_BYTES)), session)
        with self.assertRaisesRegex(ValueError, "5 MB"):
            decode_session(raw.ljust(MAX_SESSION_BYTES + 1))
        # Compact normalized bytes count, including repeated multibyte characters.
        row = session["dataset"]["items"][0]
        session["dataset"]["items"].extend({**row, "id": str(i), "body": "🌊" * 12000} for i in range(32))
        self.assertGreater(len(encode(session["dataset"])), MAX_COLLECTION_BYTES)
        self.assertLess(len(encode(session)), MAX_SESSION_BYTES)
        with self.assertRaisesRegex(ValueError, "1.5 MB"):
            validate_session(session)

    def test_accumulated_findings_count_towards_budget(self):
        session = envelope()
        row = session["dataset"]["items"][0]
        report = next(iter(session["assessments"].values()))
        for i in range(200):
            session["dataset"]["items"].append({**row, "id": str(i)})
            repeated = deepcopy(report)
            repeated["item_id"] = str(i)
            finding = repeated["findings"][0]
            finding.update(note="📝" * 500, explanation="📝" * 500, limitations=["🌊" * 300] * 3)
            repeated["findings"] = [{**finding, "id": k} for k in ("a", "b", "c")]
            repeated["limitations"] = ["🌊" * 300] * 3
            session["assessments"][str(i)] = repeated
        self.assertLess(len(encode(session["dataset"])), MAX_COLLECTION_BYTES)
        self.assertGreater(len(encode(session)), MAX_SESSION_BYTES)
        with self.assertRaisesRegex(ValueError, "5 MB"):
            validate_session(session)
