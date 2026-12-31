"""The new corpus compares behavior. Simulated wire responses test integration only."""

import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from commonlens.data import load_dataset
from commonlens.models import fingerprint, item_text
from commonlens.provider import GENERATION_SETTINGS, RUBRIC
from scripts.evaluate_scenarios import main
from scripts.inspection_evaluation import check_manifest, evaluate, load_reviews

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
ENDPOINT = "https://example.invalid/v1/chat/completions"
CONFIG = {
    "COMMONLENS_MODEL": "model-for-tests",
    "COMMONLENS_ENDPOINT": ENDPOINT,
    "COMMONLENS_API_KEY": "private-test-credential",
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def response(*findings, status="completed", refusal=False):
    payload = {"status": status, "limitations": ["Mock only"], "findings": findings}
    message = {"content": json.dumps(payload), "refusal": refusal}
    return json.dumps({"choices": [{"finish_reason": "stop", "message": message}]}).encode()


class Evaluation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_dataset(EXAMPLES / "inspection_cases.json")

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.reviews = self.root / "review.json"
        row = {
            "id": "note-01",
            "text_fingerprint": fingerprint(self.data.item("note-01")),
            "category": "support",
            "expectation": "uncertain",
            "reviewer": "test-only-A",
            "rationale": "Local judgment used only by this test.",
            "evidence": [],
        }
        self.review = {
            "source": "test fixture",
            "method": "fabricated for schema validation",
            "rubric_version": "1",
            "judgments": [row, {**row, "reviewer": "test-only-B", "expectation": "benign"}],
        }
        self.reviews.write_text(json.dumps(self.review))
        env = patch.dict(os.environ, CONFIG, clear=True)
        env.start()
        self.addCleanup(env.stop)
        wire = patch("commonlens.provider._post", side_effect=AssertionError("Unexpected transmission"))
        self.post = wire.start()
        self.addCleanup(wire.stop)

    def test_offline_report_is_repeatable_with_separate_splits_and_exclusions(self):
        out, log = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(log):
            self.assertEqual(main([]), 0)
        report = json.loads(out.getvalue())
        self.assertIn("reserved", log.getvalue())
        self.assertIn("note-22", log.getvalue())
        self.assertEqual(report["inspection"]["missed"], ["roll"])
        run = report["evaluation"]
        self.assertEqual(run, evaluate(EXAMPLES))
        self.assertEqual(run["manifest"]["review_status"], "unreviewed")
        self.assertEqual(len(run["text_fingerprints"]), 54)
        self.assertEqual(
            run["offline"]["excluded"], {"note-53": "out_of_scope", "note-54": "unsupported_language"}
        )
        old, new = run["baseline"], run["offline"]
        self.assertEqual(old["flagged"], ["note-22", "note-30"])
        self.assertEqual(new["flagged"], [])
        for key in old["flagged"]:
            self.assertEqual(new["assessments"][key]["status"], "insufficient_context")
        self.assertEqual(old["counts"]["benign_clear"], new["counts"]["benign_clear"])
        self.assertEqual(old["by_split"]["development"]["counts"]["positive_category_detected"], [2, 14])
        self.assertEqual(new["by_split"]["development"]["counts"]["positive_category_detected"], [10, 14])
        self.assertEqual(old["by_split"]["reserved"], new["by_split"]["reserved"])
        self.assertEqual(new["by_split"]["reserved"]["counts"]["positive_category_detected"], [0, 6])
        self.assertIn("note-42", new["by_family"]["outside_advice"]["missed"])
        self.assertEqual(new["by_category"]["choice"]["counts"]["positive_category_detected"], [5, 7])
        self.assertNotIn("note-42", json.dumps(evaluate(EXAMPLES, "development")))
        self.post.assert_not_called()

    def test_families_stay_together_and_reference_evidence_is_exact(self):
        for change in ({"split": "reserved"}, {"id": "note-02"}, {"evidence": ["made up"]}, {"evidence": []}):
            manifest = read(EXAMPLES / "inspection_manifest.json")
            manifest["cases"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                check_manifest(self.data, manifest)
        manifest = read(EXAMPLES / "inspection_manifest.json")
        manifest["review_status"] = "independent"
        with self.assertRaises(ValueError):
            check_manifest(self.data, manifest)

    def test_validate_baseline_before_transmission(self):
        for name in ("inspection_cases.json", "inspection_manifest.json", "inspection_v02.json"):
            shutil.copyfile(EXAMPLES / name, self.root / name)
        snapshot = self.root / "inspection_v02.json"
        for field, value in (("version", "0.3.0"), ("text_fingerprint", "stale"), ("language", "id")):
            data = read(EXAMPLES / snapshot.name)
            data["assessments"]["note-01"][field] = value
            snapshot.write_text(json.dumps(data))
            with self.subTest(field=field), self.assertRaises(ValueError):
                evaluate(self.root, contextual=True, send_to=ENDPOINT)
        manifest = self.root / "inspection_manifest.json"
        revised = read(manifest)
        revised["cases"][0]["rationale"] = "Changed after baseline capture"
        manifest.write_text(json.dumps(revised))
        with self.assertRaisesRegex(ValueError, "Frozen"):
            evaluate(self.root)
        self.post.assert_not_called()

    def test_preserve_disagreement_without_relabeling_the_reference(self):
        result = evaluate(EXAMPLES, reviews=self.reviews)
        self.assertEqual(result.pop("reviews"), {"status": "external_unverified", **self.review})
        comparison = result.pop("review_comparison")
        self.assertEqual(len(comparison["disagreements"]), 1)
        self.assertEqual(result, evaluate(EXAMPLES))
        self.assertFalse(evaluate(EXAMPLES, "reserved", reviews=self.reviews)["reviews"]["judgments"])
        for change in (
            {"text_fingerprint": "stale"},
            {"reviewer": "test-only-B"},
            {"expectation": "positive"},
            {"evidence": ["elsewhere"]},
        ):
            data = read(self.reviews)
            data["judgments"][0].update(change)
            path = self.root / "invalid.json"
            path.write_text(json.dumps(data))
            with self.subTest(change=change), self.assertRaises(ValueError):
                load_reviews(self.data, path)

    def test_provider_configuration_is_not_consent(self):
        log = io.StringIO()
        target = self.root / "preview.json"
        with redirect_stderr(log):
            self.assertEqual(main(["--contextual", "--split", "reserved", "--output", str(target)]), 0)
            self.assertFalse(target.exists())
            target.write_text("Prior model run")
            with self.assertRaises(SystemExit) as exit_status:
                main(["--contextual", "--output", str(target), "--send-to", ENDPOINT])
            self.assertEqual(exit_status.exception.code, 2)
            self.assertEqual(target.read_text(), "Prior model run")
            for args in (
                {"send_to": ENDPOINT},
                {"contextual": True, "send_to": "https://elsewhere.invalid"},
                {"contextual": True, "send_to": ENDPOINT, "max_requests": 0},
                {"contextual": True, "send_to": ENDPOINT, "max_requests": 61},
            ):
                with self.subTest(args=args), self.assertRaises(ValueError):
                    evaluate(EXAMPLES, **args)
            del os.environ["COMMONLENS_API_KEY"]
            with self.assertRaisesRegex(ValueError, "No requests sent"):
                evaluate(EXAMPLES, contextual=True, send_to=ENDPOINT)
        for value in (
            ENDPOINT,
            "model-for-tests",
            "noticeboard-v1",
            "title and body",
            "reserved",
            "planned_requests",
            "max_requests",
            "Preview only",
        ):
            self.assertIn(value, log.getvalue())
        self.assertNotIn(CONFIG["COMMONLENS_API_KEY"], log.getvalue())
        self.post.assert_not_called()

    def test_bounded_adapter_and_saved_failures(self):
        log, summary = io.StringIO(), io.StringIO()
        finding = {
            "category": "support",
            "status": "tentative",
            "explanation": "Test observation.",
            "quotes": ["This is true because I am honest."],
            "limitations": ["Mock only"],
        }
        invalid = {**finding, "quotes": ["missing"]}
        outcomes = iter(
            [
                response(finding, invalid),
                response(refusal=True),
                b"not-json",
                TimeoutError(),
                response(status="insufficient_context"),
                response(),
                response(invalid),
                response(),
            ]
        )

        def send(target, body, key):
            self.assertIn("planned_requests", log.getvalue())
            self.assertEqual(target.geturl(), ENDPOINT)
            self.assertEqual(key, CONFIG["COMMONLENS_API_KEY"])
            request = json.loads(body)
            item = self.data.items[self.post.call_count - 1]
            system, user = request.pop("messages")
            self.assertEqual(request, {"model": "model-for-tests", **GENERATION_SETTINGS})
            self.assertIn(RUBRIC, system["content"])
            self.assertEqual(user["role"], "user")
            self.assertEqual(json.loads(user["content"]), {"text": item_text(item)})
            self.assertNotIn("Local judgment", body.decode())
            self.assertNotIn("sincerity_as_proof", body.decode())
            outcome = next(outcomes)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

        self.post.side_effect = send
        output = self.root / "batch.json"
        with redirect_stderr(log), redirect_stdout(summary):
            status = main(
                [
                    "--contextual",
                    "--send-to",
                    ENDPOINT,
                    "--max-requests",
                    "8",
                    "--reviews",
                    str(self.reviews),
                    "--output",
                    str(output),
                ]
            )
        self.assertEqual(status, 1)
        self.assertEqual(self.post.call_count, 8)
        self.assertNotIn(
            CONFIG["COMMONLENS_API_KEY"], log.getvalue() + summary.getvalue() + output.read_text()
        )
        live = read(output)["evaluation"]["contextual"]
        reports = live["assessments"]
        self.assertEqual(live["plan"]["ids"], list(reports))
        self.assertEqual(live["plan"]["generation_settings"], GENERATION_SETTINGS)
        self.assertEqual(live["plan"]["planned_requests"], 8)
        self.assertEqual(set(live["attempt_seconds"]), set(reports))
        self.assertEqual(len(live["excluded"]), 46)
        self.assertEqual(live["excluded"]["note-09"], "request_limit")
        self.assertEqual(live["excluded"]["note-54"], "unsupported_language")
        self.assertEqual(reports["note-01"]["provenance"]["model"], "model-for-tests")
        self.assertEqual(reports["note-01"]["status"], "partial")
        self.assertEqual(reports["note-01"]["findings"][0]["spans"][0]["quote"], finding["quotes"][0])
        for key, message in (
            ("note-02", "refused"),
            ("note-03", "Invalid"),
            ("note-04", "timed out"),
            ("note-07", "evidence"),
        ):
            self.assertIn(message, reports[key]["limitations"][0])
        counts = live["counts"]
        self.assertEqual(counts["failed"], [4, 8])
        self.assertEqual(counts["partial"], [1, 8])
        self.assertEqual(counts["valid_spans"], [1, 1])
        self.assertEqual(counts["positive_category_detected"], [1, 4])
        for key in ("benign_failed", "benign_abstentions", "benign_clear"):
            self.assertEqual(counts[key], [1, 3])


class SuppliedEvaluation(unittest.TestCase):
    """Workshop letters and both fictional reviewer IDs are integration fixtures."""

    inputs = {
        "corpus": EXAMPLES / "reading_cases.json",
        "manifest": EXAMPLES / "reading_manifest.json",
    }

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.args = ["--corpus", str(self.inputs["corpus"]), "--manifest", str(self.inputs["manifest"])]
        env = patch.dict(os.environ, CONFIG, clear=True)
        env.start()
        self.addCleanup(env.stop)
        wire = patch("commonlens.provider._post", side_effect=AssertionError("Unexpected transmission"))
        self.post = wire.start()
        self.addCleanup(wire.stop)

    def save(self, data, filename="saved.json"):
        path = self.root / filename
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_supplied_material_without_snapshot_and_explicit_matching_snapshot(self):
        run = evaluate(self.root, **self.inputs)
        self.assertNotIn("baseline", run)
        self.assertEqual(set(run["offline"]["by_group"]), {"explicit", "contextual"})
        explicit = evaluate(self.root, group="explicit", **self.inputs)
        self.assertEqual(explicit["offline"]["counts"], run["offline"]["by_group"]["explicit"]["counts"])
        self.assertNotIn("kiln-a", explicit["text_fingerprints"])
        self.assertIn("sincerity_as_proof", explicit["offline"]["by_mechanism"])
        self.assertIn("dye_yield", explicit["offline"]["by_family"])
        path = EXAMPLES / "reading_v02.json"
        compared = evaluate(self.root, group="explicit", saved=path, **self.inputs)
        self.assertEqual(compared["saved"]["commit"], read(path)["commit"])
        self.assertEqual(compared["paired_reference"]["ids"], list(explicit["text_fingerprints"]))
        self.assertEqual(compared["offline"], explicit["offline"])
        snapshot = read(path)
        snapshot["manifest_fingerprint"] = "stale"
        with self.assertRaisesRegex(ValueError, "Snapshot"):
            evaluate(self.root, **self.inputs, saved=self.save(snapshot))
        self.post.assert_not_called()

    def test_reference_scope_and_group_validation_before_transmission(self):
        manifest = read(self.inputs["manifest"])
        manifest["origin"] = "user_supplied"
        row = next(c for c in manifest["cases"] if c["id"] == "queue-a")
        row.update(
            category="support",
            expectation="benign",
            rationale="The statement gives a reason to check tickets.",
        )
        for scope, flagged in (("category", False), ("item", True)):
            row["scope"] = scope
            run = evaluate(self.root, corpus=self.inputs["corpus"], manifest=self.save(manifest))
            self.assertEqual("queue-a" in run["offline"]["flagged"], flagged)
        for change in ({"group": "other"}, {"mechanism": None}, {"scope": "global"}):
            source = read(self.inputs["manifest"])
            source["cases"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                evaluate(
                    self.root,
                    corpus=self.inputs["corpus"],
                    manifest=self.save(source),
                    contextual=True,
                    send_to=ENDPOINT,
                )
        with self.assertRaises(ValueError):
            evaluate(self.root, corpus=self.inputs["corpus"])
        self.post.assert_not_called()

    def test_replay_checks_same_id_and_text_and_ignores_previous_scores(self):
        run = evaluate(self.root, **self.inputs)
        report = run["offline"]["assessments"]["queue-a"]
        original = self.save(report)
        single = evaluate(self.root, **self.inputs, saved=original)
        self.assertEqual(single["paired_reference"]["ids"], ["queue-a"])
        self.assertEqual(single["saved"]["excluded"]["kiln-a"], "not_saved")
        data = read(self.inputs["corpus"])
        item = next(x for x in data["items"] if x["id"] == "queue-a")
        item["title"] += " (updated)"
        with self.assertRaisesRegex(ValueError, "stale"):
            evaluate(
                self.root,
                corpus=self.save(data, "changed.json"),
                manifest=self.inputs["manifest"],
                saved=original,
            )
        forged = {**run["offline"], "counts": {"failed": [999, 999]}}
        previous = self.save({"evaluation": {"offline": forged}})
        replay = evaluate(self.root, **self.inputs, saved=previous, saved_run="offline")
        self.assertEqual(replay["saved"]["counts"], run["offline"]["counts"])
        with self.assertRaisesRegex(ValueError, "Missing saved"):
            evaluate(self.root, **self.inputs, saved=previous, saved_run="contextual")
        report["findings"][0]["spans"][0]["quote"] = "invented"
        with self.assertRaisesRegex(ValueError, "evidence"):
            evaluate(self.root, **self.inputs, saved=self.save(report))
        with self.assertRaisesRegex(ValueError, "unknown item"):
            evaluate(self.root, **self.inputs, saved=self.save({"assessments": {"unknown": report}}))
        self.post.assert_not_called()

    def test_session_replay_keeps_different_methods_and_matched_ids_separate(self):
        from commonlens.models import Options

        dataset = load_dataset(self.inputs["corpus"])
        current = evaluate(self.root, **self.inputs)
        report = current["offline"]["assessments"]["queue-a"]
        report["findings"][0].update(note="A private test note", review="disputed")
        other = read(EXAMPLES / "reading_v02.json")["assessments"]["kiln-b"]
        session = {
            "format": "commonlens-session",
            "schema_version": 1,
            "version": current["version"],
            "dataset": dataset.to_dict(),
            "settings": {
                "profile_id": dataset.profiles[0].id,
                "query": "",
                "k": 4,
                "topics": dataset.topics,
                "options": Options().__dict__,
                "displayed": {"left": "baseline", "right": "commonlens"},
            },
            "assessments": {"queue-a": report, "kiln-b": other},
        }
        run = evaluate(
            self.root, **self.inputs, saved=self.save(session), reviews=EXAMPLES / "reading_reviews.json"
        )
        self.assertEqual(run["saved"]["assessments"]["queue-a"], report)
        self.assertEqual(run["saved"]["source"], "session")
        self.assertEqual(len(run["saved"]["methods"]), 2)
        for method in run["saved"]["methods"]:
            self.assertEqual(method["review_comparison"]["paired"]["ids"], method["ids"])
            self.assertEqual(method["paired_reference"]["offline"]["counts"]["failed"], [0, 1])
        self.assertEqual(run["review_comparison"]["paired"]["ids"], ["kiln-b", "queue-a"])
        with self.assertRaisesRegex(ValueError, "offline"):
            evaluate(self.root, **self.inputs, saved=self.save(session), contextual=True, send_to=ENDPOINT)
        path = self.save(session)
        path.write_text('{"version":"duplicate",' + path.read_text()[1:])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            evaluate(self.root, **self.inputs, saved=path)
        self.post.assert_not_called()

    def test_interruption_preserves_checkpoint_without_labeling_pending_calls(self):
        logs = io.StringIO()
        output = self.root / "batch.json"
        checkpoint = self.root / "intermediate.json"

        def interrupt_second_request(*args):
            if self.post.call_count == 1:
                self.assertIn("workshop-letters-v1", logs.getvalue())
                return response()
            checkpoint.write_bytes(output.read_bytes())
            raise KeyboardInterrupt

        self.post.side_effect = interrupt_second_request
        args = self.args + [
            "--group",
            "contextual",
            "--contextual",
            "--max-requests",
            "3",
            "--send-to",
            ENDPOINT,
            "--output",
            str(output),
        ]
        with redirect_stderr(logs), redirect_stdout(logs):
            self.assertEqual(main(args), 130)
        self.assertEqual(self.post.call_count, 2)
        live = read(output)["evaluation"]["contextual"]
        first, second, third = live["plan"]["ids"]
        self.assertEqual(live["status"], "interrupted")
        self.assertEqual(live["attempted_ids"], [first, second])
        self.assertEqual(list(live["attempt_started_utc"]), [first, second])
        self.assertEqual(live["excluded"][second], "unknown_outcome")
        self.assertEqual(live["excluded"][third], "not_attempted")
        self.assertEqual(live["counts"]["failed"], [0, 1])
        self.assertEqual(live["assessments"], read(checkpoint)["assessments"])
        self.assertNotIn(
            CONFIG["COMMONLENS_API_KEY"], logs.getvalue() + output.read_text() + checkpoint.read_text()
        )
        self.post.reset_mock()
        for path in (output, checkpoint):
            replay = evaluate(
                self.root, **self.inputs, saved=path, saved_run="contextual", group="contextual"
            )
            self.assertEqual(replay["saved"]["assessments"], live["assessments"])
            self.assertEqual(replay["paired_reference"]["ids"], [first])
            self.assertEqual(replay["saved"]["excluded"], live["excluded"])
        self.post.assert_not_called()

    def test_output_protection_applies_to_every_run(self):
        prior = self.save({"old": "keep"})
        with redirect_stderr(io.StringIO()):
            for options in (["--output", str(prior)], ["--contextual", "--send-to", ENDPOINT]):
                with self.assertRaises(SystemExit) as status:
                    main(self.args + options)
                self.assertEqual(status.exception.code, 2)
        self.assertEqual(read(prior), {"old": "keep"})
        self.post.assert_not_called()

    def test_in_memory_interruption_and_replay_ignore_untrusted_plan_extras(self):
        self.post.side_effect = [response(), KeyboardInterrupt()]
        with redirect_stderr(io.StringIO()):
            batch = evaluate(self.root, **self.inputs, contextual=True, send_to=ENDPOINT, max_requests=3)
        live = batch["contextual"]
        self.assertEqual(live["status"], "interrupted")
        self.assertEqual(list(live["assessments"]), [live["plan"]["ids"][0]])
        live["plan"]["unexpected"] = "do-not-copy"
        prior = self.save(batch)
        replay = evaluate(self.root, **self.inputs, saved=prior)
        self.assertNotIn("do-not-copy", json.dumps(replay))
        self.assertEqual(replay["saved"]["assessments"], live["assessments"])
        self.assertEqual(self.post.call_count, 2)
