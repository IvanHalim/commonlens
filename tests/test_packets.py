"""Invented test returns on fictional workshop letters. No human or provider data."""

import csv
import json
import unittest
from copy import deepcopy
from dataclasses import replace
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory

from commonlens.data import load_dataset
from commonlens.inspection import inspect_item
from commonlens.models import item_text
from commonlens.provider import RUBRIC_VERSION
from scripts.inspection_evaluation import load_reviews
from scripts.review_packets import _packet, freeze, load_frozen_reviews, make_packets, quality

CASES = Path(__file__).resolve().parents[1] / "examples" / "reading_cases.json"


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))


def save_rows(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows(rows)


def fake_return(path, entries, *, exposed=False):
    rows = read_rows(path)
    declaration = [
        "2026-01-02",
        "test fixture",
        "fictional",
        "unfamiliar",
        "unblinded" if exposed else "none",
        "saw other answers" if exposed else "",
    ]
    for row, value in zip(rows[2:8], declaration):
        row[1] = value
    for key, values in entries.items():
        row = next(r for r in rows[9:] if tuple(r[: len(key)]) == key)
        row[len(key) :] = values
    save_rows(path, rows)


class PacketTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        self.first, self.second = folder / "first", folder / "second"
        self.a, self.b = self.first / "A.csv", self.first / "B.csv"
        d = load_dataset(CASES)
        self.data = replace(d, items=d.items[:2])
        make_packets(self.data, self.first, ["A", "B"])
        self.item = self.data.items[0]
        self.record = inspect_item(self.item)
        self.positive = ["positive", "invented rationale", self.item.title, "", "", ""]
        self.report = {
            "evaluation": {
                "dataset_fingerprint": self.data.fingerprint(),
                "rubric_version": RUBRIC_VERSION,
                "offline": {
                    "run_id": "00000000-0000-4000-8000-000000000001",
                    "assessments": {self.item.id: self.record},
                },
            }
        }

    def test_first_contains_exact_passages_and_no_answers(self):
        page = self.a.with_suffix(".html").read_text("utf-8")
        for item in self.data.items:
            self.assertIn(f"<pre>{escape(item_text(item))}</pre>", page)
            self.assertIn(escape(item.source), page)
        rows = read_rows(self.a)
        self.assertEqual(len(rows[9:]), 3 * len(self.data.items))
        self.assertTrue(all(row[2:] == [""] * 6 for row in rows[9:]))
        finding = self.record["findings"][0]
        for hidden in (
            finding["explanation"],
            self.record["limitations"][0],
            "00000000-0000-4000-8000-000000000001",
            self.item.id,
        ):
            self.assertNotIn(hidden, page + str(rows))
        with self.assertRaises(ValueError):
            freeze(self.data, [self.a])
        with self.assertRaises(FileExistsError):
            make_packets(self.data, self.first, ["A"])
        with self.assertRaises(ValueError):
            make_packets(self.data, self.second, ["../escape"])

    def test_partial_first_import_preserves_uncertainty_and_disagreement(self):
        fake_return(
            self.a,
            {
                ("P001", "support"): self.positive,
                ("P002", "choice"): ["uncertain", "missing context", "", "", "", ""],
                ("P001", "treatment"): ["benign", "outside reading", "", "", "", "other article"],
            },
        )
        fake_return(self.b, {("P001", "support"): ["benign", "different", "", "", "", ""]})
        raw = freeze(self.data, [self.a, self.b])
        path = self.first / "frozen.json"
        path.write_text(json.dumps(raw), "utf-8")
        result = load_reviews(self.data, path)
        self.assertEqual(result["status"], "external_unverified")
        self.assertEqual(
            [(j["reviewer"], j["expectation"]) for j in result["judgments"]],
            [("A", "positive"), ("A", "uncertain"), ("B", "benign")],
        )
        self.assertEqual(result["separate_judgments"][0]["external_context"], "other article")
        raw["submissions"][0]["answers"][0]["rationale"] += " edited"
        with self.assertRaisesRegex(ValueError, "altered"):
            load_frozen_reviews(self.data, raw)

    def test_missing_duplicate_invalid_and_stale_first_returns(self):
        fake_return(self.a, {})
        with self.assertRaisesRegex(ValueError, "No answers"):
            freeze(self.data, [self.a])
        for bad in ("", "not in the letter"):
            fake_return(self.a, {("P001", "support"): [*self.positive[:2], bad, "", "", ""]})
            with self.assertRaisesRegex(ValueError, "Evidence|quote"):
                freeze(self.data, [self.a])
        fake_return(self.a, {("P001", "support"): self.positive}, exposed=True)
        raw = freeze(self.data, [self.a])
        result = load_frozen_reviews(self.data, raw)
        self.assertFalse(result["judgments"])
        self.assertEqual(len(result["separate_judgments"]), 1)
        revised = replace(self.data, items=(replace(self.item, body="edited"), self.data.items[1]))
        with self.assertRaisesRegex(ValueError, "Stale"):
            freeze(revised, [self.a])
        with self.assertRaisesRegex(ValueError, "Duplicate reviewer"):
            freeze(self.data, [self.a, self.a])
        rows = read_rows(self.a)
        save_rows(self.a, rows + [rows[9]])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            freeze(self.data, [self.a])

    def prepare_second(self):
        for path in (self.a, self.b):
            fake_return(path, {("P001", "support"): self.positive})
        self.frozen = load_frozen_reviews(self.data, freeze(self.data, [self.a, self.b]))
        self.options = {"frozen": self.frozen, "report": self.report, "seed": 91}
        make_packets(self.data, self.second, ["A", "B"], **self.options)

    def test_pending_and_no_findings_are_unavailable(self):
        pending = quality(self.data, self.report)
        self.assertEqual(pending["status"], "pending")
        self.assertEqual(len(pending["runs"]["offline"]["unreviewed"]), 1)
        self.record["findings"] = []
        self.prepare_second()
        self.assertFalse((self.second / "A.csv").exists())
        empty = quality(self.data, self.report)
        self.assertEqual(empty["status"], "no_findings")
        self.assertIsNone(empty["runs"]["offline"]["support_counts"])

    def test_second_requires_frozen_answers_and_separates_external_context(self):
        self.prepare_second()
        path = self.second / "A.csv"
        fake_return(path, {("F001",): ["unsupported", "", "no", "other source"]})
        with self.assertRaisesRegex(ValueError, "Freeze"):
            quality(self.data, self.report, [path])
        with self.assertRaisesRegex(ValueError, "rationale"):
            quality(self.data, responses=[path], **self.options)
        fake_return(path, {("F001",): ["unsupported", "test", "no", "other source"]})
        q = quality(self.data, responses=[path], **self.options)
        self.assertEqual(q["runs"]["offline"]["separate_rows"], 1)
        self.assertEqual(q["separate_judgments"][0]["external_context"], "other source")
        self.assertFalse(q["judgments"])
        self.assertIsNone(q["runs"]["offline"]["support_counts"])
        self.report["evaluation"]["rubric_version"] = "different"
        with self.assertRaisesRegex(ValueError, "rubric"):
            quality(self.data, responses=[path], **self.options)

    def test_second_preserves_exact_findings_and_individual_readings(self):
        # Synthetic second method to test blinding and identical finding IDs across runs.
        other = deepcopy(self.record)
        other["provenance"].update(analyzer="contextual", model="hidden-model", prompt_version="1")
        other["status"] = "partial"
        other["limitations"] = [
            "1 of 2 model observations failed validation and were omitted.",
            "The next paragraph could change the interpretation.",
        ]
        other["findings"][0].update(explanation="<script>mock only</script>", note="private note")
        self.report["evaluation"]["contextual"] = {
            "run_id": "00000000-0000-4000-8000-000000000002",
            "assessments": {self.item.id: other},
        }
        self.prepare_second()
        paths = []
        for name, label, link in [("A", "supported", "support"), ("B", "partly_supported", "no")]:
            path = self.second / f"{name}.csv"
            paths.append(path)
            page = path.with_suffix(".html").read_text("utf-8")
            for hidden in (
                "hidden-model",
                "00000000-0000-4000-8000-000000000002",
                "<script>",
                "private note",
                "invented rationale",
                "model observations failed",
                "explicit patterns only",
                "one example per pattern",
            ):
                self.assertNotIn(hidden, page)
            self.assertIn(escape(other["findings"][0]["explanation"]), page)
            self.assertIn(escape(other["limitations"][1]), page)
            self.assertIn(escape(self.record["findings"][0]["limitations"][0]), page)
            self.assertIn(escape(other["findings"][0]["spans"][0]["quote"]), page)
            _, _, index = _packet(self.data, name, **self.options)
            key = next(k for k, (ref, *_) in index.items() if ref["run"] == "contextual")
            fake_return(path, {key: [label, "invented rationale", link, ""]})
        q = quality(self.data, responses=paths, **self.options)
        self.assertEqual(q["seed"], 91)
        self.assertEqual(len(q["disagreements"]), 1)
        run = q["runs"]["contextual"]
        self.assertEqual((run["reviewed_passages"], run["reviewed_findings"]), (1, 1))
        self.assertEqual((run["reviewers"], run["judgment_rows"]), (2, 2))
        self.assertEqual(run["support_counts"]["supported"], [1, 2])
        self.assertEqual(len(q["runs"]["offline"]["unreviewed"]), 1)
        self.assertIsNone(q["runs"]["offline"]["support_counts"])

    def test_second_rejects_wrong_concern_and_changed_run_evidence_or_explanation(self):
        self.prepare_second()
        path = self.second / "A.csv"
        fake_return(path, {("F001",): ["uncertain", "test", "choice", ""]})
        with self.assertRaisesRegex(ValueError, "earlier positive"):
            quality(self.data, responses=[path], **self.options)
        fake_return(path, {("F001",): ["uncertain", "test", "support", ""]})
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            quality(self.data, responses=[path, path], **self.options)
        with self.assertRaisesRegex(ValueError, "Stale"):
            quality(self.data, self.report, [path], self.frozen, 92)
        title = self.item.title
        for change in ("run", "explanation", "evidence"):
            altered = deepcopy(self.report)
            run = altered["evaluation"]["offline"]
            finding = run["assessments"][self.item.id]["findings"][0]
            if change == "run":
                run["run_id"] = "00000000-0000-4000-8000-000000000003"
            elif change == "explanation":
                finding["explanation"] += " Changed."
            else:
                finding["spans"] = [{"start": 0, "end": len(title), "quote": title}]
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "Stale"):
                quality(self.data, altered, [path], self.frozen, 91)
