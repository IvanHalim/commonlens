"""Case-level comparisons for a frozen synthetic corpus. No labels enter inspection."""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic

from commonlens import __version__
from commonlens.data import MAX_BYTES, Dataset, json_loads, load_dataset
from commonlens.inspection import ANALYZER_VERSION, inspect_item, validate_assessment
from commonlens.models import fingerprint, item_text, string
from commonlens.provider import GENERATION_SETTINGS, PROMPT_VERSION, RUBRIC_VERSION, provider_info

SPLITS = ("development", "reserved")
CATEGORIES = ("support", "choice", "treatment")
BASE_COMMIT = "125e36268f090bde5ba97fdb38ba5e5101bde4c5"


def _read(path: Path) -> dict:
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("Evaluation file exceeds 2 MB")
    data = json_loads(path.read_text("utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")
    return data


def _check_judgment(row: dict, text: str):
    if row["category"] not in CATEGORIES or row["expectation"] not in (
        "positive",
        "benign",
        "uncertain",
        "out_of_scope",
    ):
        raise ValueError("Invalid category or expectation")
    string(row["rationale"], "rationale", 1200)
    quotes = row["evidence"]
    if not isinstance(quotes, list) or (row["expectation"] == "positive" and not quotes):
        raise ValueError("Evidence must be a list, nonempty for positive cases")
    if any(not isinstance(q, str) or not q.strip() or q not in text for q in quotes):
        raise ValueError("Reference evidence must quote the current item exactly")


def check_manifest(dataset: Dataset, manifest: dict):
    if (
        type(manifest.get("schema_version")) is not int
        or manifest["schema_version"] != 1
        or manifest.get("origin") != "machine_authored_synthetic"
        or manifest.get("review_status") != "unreviewed"
        or not isinstance(manifest.get("cases"), list)
    ):
        raise ValueError("Expected the unreviewed synthetic manifest v1")
    families, ids = {}, set()
    for case in manifest["cases"]:
        if not isinstance(case, dict) or case.keys() != {
            "id",
            "family",
            "category",
            "language",
            "split",
            "expectation",
            "rationale",
            "evidence",
        }:
            raise ValueError("Unexpected manifest case fields")
        item = dataset.item(case["id"])
        if item.id in ids:
            raise ValueError("Duplicate manifest ID")
        ids.add(item.id)
        string(case["language"], "language", 32)
        family = string(case["family"], "family", 100)
        split = case["split"]
        if split not in SPLITS or families.setdefault(family, split) != split:
            raise ValueError("Invalid split or family spans multiple splits")
        _check_judgment(case, item_text(item))
    if len(ids) != len(dataset.items):
        raise ValueError("Manifest must cover the full corpus")


def load_reviews(dataset: Dataset, path: Path) -> dict:
    """Import separate, attributed judgments. Never certify the source or replace expectations."""
    data = _read(path)
    if (
        data.keys() != {"source", "method", "rubric_version", "judgments"}
        or data["rubric_version"] != RUBRIC_VERSION
        or not isinstance(data["judgments"], list)
        or not data["judgments"]
    ):
        raise ValueError("Expected a documented review file with judgments for this rubric")
    string(data["source"], "review source")
    string(data["method"], "review method", 1200)
    seen = set()
    for row in data["judgments"]:
        if not isinstance(row, dict) or row.keys() != {
            "id",
            "text_fingerprint",
            "reviewer",
            "expectation",
            "category",
            "rationale",
            "evidence",
        }:
            raise ValueError("Unexpected review fields")
        item = dataset.item(row["id"])
        key = (item.id, string(row["reviewer"], "reviewer", 100), string(row["category"], "category"))
        if key in seen or row["text_fingerprint"] != fingerprint(item):
            raise ValueError("Duplicate judgment or stale reviewed text")
        seen.add(key)
        _check_judgment(row, item_text(item))
    return {"status": "external_unverified", **data}


def _summarize(cases, assessments, texts):
    """Denominators include attempted failures. Only completed empty scans are clear negatives."""
    positive, missed, benign, flagged = [], [], [], []
    states, benign_states = Counter(), Counter()
    uncertain, uncertain_flags, valid, spans = 0, 0, 0, 0
    for case in cases:
        key = case["id"]
        report = assessments[key]
        state = report["status"]
        states[state] += 1
        found = {finding["category"] for finding in report["findings"]}
        if case["expectation"] == "positive":
            positive.append(key)
            if case["category"] not in found:
                missed.append(key)
        elif case["expectation"] == "benign":
            benign.append(key)
            if found:
                flagged.append(key)
            else:
                benign_states[state] += 1
        else:
            uncertain += 1
            uncertain_flags += bool(found)
        for finding in report["findings"]:
            for span in finding["spans"]:
                spans += 1
                a, b = span["start"], span["end"]
                valid += 0 <= a < b <= len(texts[key]) and texts[key][a:b] == span["quote"]
    return {
        "counts": {
            "positive_category_detected": [len(positive) - len(missed), len(positive)],
            "benign_flagged": [len(flagged), len(benign)],
            "benign_clear": [benign_states["completed"], len(benign)],
            "benign_abstentions": [benign_states["insufficient_context"], len(benign)],
            "benign_failed": [benign_states["failed"], len(benign)],
            "uncertain_flagged": [uncertain_flags, uncertain],
            "all_abstentions": [states["insufficient_context"], len(cases)],
            "failed": [states["failed"], len(cases)],
            "partial": [states["partial"], len(cases)],
            "valid_spans": [valid, spans],
        },
        "missed": missed,
        "flagged": flagged,
    }


def _exclusion(case):
    if case["language"] != "en":
        return "unsupported_language"
    if case["expectation"] == "out_of_scope":
        return "out_of_scope"
    return None


def score(dataset, cases, assessments):
    texts = {}
    included, excluded = [], {}
    for case in cases:
        key = case["id"]
        item = dataset.item(key)
        reason = _exclusion(case)
        if key not in assessments:
            excluded[key] = reason or "request_limit"
            continue
        report = validate_assessment(item, assessments[key])
        if case["language"] != report["language"]:
            raise ValueError("Assessment language differs from the declared language")
        if reason:
            excluded[key] = reason
        elif report["status"] == "not_analyzed":
            excluded[key] = "not_analyzed"
        else:
            included.append(case)
            texts[key] = item_text(item)
    result = _summarize(included, assessments, texts)
    for field in ("category", "family", "split"):
        groups = defaultdict(list)
        for case in included:
            groups[case[field]].append(case)
        result[f"by_{field}"] = {
            name: _summarize(group, assessments, texts) for name, group in groups.items()
        }
    return {**result, "excluded": excluded, "assessments": assessments}


def batch(dataset, cases, split, limit, send_to):
    """Disclose the plan, then issue at most one request per selected, in-scope item."""
    if type(limit) is not int or not 1 <= limit <= 60:
        raise ValueError("--max-requests must be an integer from 1 to 60")
    info = provider_info()
    if not info["ready"]:
        raise ValueError(info["error"] + " No requests sent.")
    selected = [c for c in cases if not _exclusion(c)][:limit]
    plan = {
        "destination": info["destination"],
        "model": info["model"],
        "fields": info["fields"],
        "corpus": dataset.metadata["id"],
        "dataset_fingerprint": dataset.fingerprint(),
        "split": split,
        "planned_requests": len(selected),
        "max_requests": limit,
        "ids": [c["id"] for c in selected],
        "generation_settings": GENERATION_SETTINGS,
        "prompt_version": PROMPT_VERSION,
        "rubric_version": RUBRIC_VERSION,
    }
    print("Contextual evaluation plan", json.dumps(plan, indent=2), file=sys.stderr, flush=True)
    if send_to is None:
        print("Preview only. Add --send-to with the exact destination to run this batch.", file=sys.stderr)
        return {"status": "preview", "plan": plan}
    if not isinstance(send_to, str) or send_to != info["destination"]:
        raise ValueError("Consent must match the exact configured destination")
    start, stamp = monotonic(), datetime.now(timezone.utc).isoformat()
    reports, timings = {}, {}
    for case in selected:
        key = case["id"]
        before = monotonic()
        reports[key] = inspect_item(
            dataset.item(key), language=case["language"], contextual=True, consent=send_to
        )
        timings[key] = round(monotonic() - before, 4)
    return {
        "status": "executed",
        "plan": plan,
        "started_utc": stamp,
        "seconds": round(monotonic() - start, 4),
        "attempt_seconds": timings,
        **score(dataset, cases, reports),
    }


def evaluate(examples: Path, split="all", *, reviews=None, contextual=False, max_requests=5, send_to=None):
    dataset = load_dataset(examples / "inspection_cases.json")
    manifest = _read(examples / "inspection_manifest.json")
    check_manifest(dataset, manifest)
    digest = hashlib.sha256(json.dumps(manifest, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    snapshot = _read(examples / "inspection_v02.json")
    if (
        snapshot.get("dataset_fingerprint") != dataset.fingerprint()
        or snapshot.get("manifest_fingerprint") != digest
        or snapshot.get("commit") != BASE_COMMIT
        or not isinstance(snapshot.get("assessments"), dict)
        or snapshot["assessments"].keys() != {x.id for x in dataset.items}
    ):
        raise ValueError("Frozen v0.2 run does not match the corpus and split manifest")
    if split not in ("all", *SPLITS):
        raise ValueError("Unknown split")
    if type(contextual) is not bool or (not contextual and send_to is not None):
        raise ValueError("Sending requires explicit --contextual")
    cases = [c for c in manifest["cases"] if split in ("all", c["split"])]
    old, new = {}, {}
    for case in cases:
        key = case["id"]
        prior = validate_assessment(dataset.item(key), snapshot["assessments"][key])
        p = prior["provenance"]
        if (prior["version"], p["analyzer"], p["analyzer_version"]) != ("0.2.0", "offline", "1"):
            raise ValueError("Wrong baseline analyzer")
        old[key] = prior
        new[key] = inspect_item(dataset.item(key), language=case["language"])
    result = {
        "version": __version__,
        "dataset_fingerprint": dataset.fingerprint(),
        "text_fingerprints": {key: assessment["text_fingerprint"] for key, assessment in new.items()},
        "manifest_fingerprint": digest,
        "manifest": {**manifest, "cases": cases},
        "split": split,
        "seed": None,
        "rubric_version": RUBRIC_VERSION,
        "analyzer_version": ANALYZER_VERSION,
        "prompt_version": PROMPT_VERSION,
        "baseline": {
            "commit": BASE_COMMIT,
            "python_version": snapshot["python_version"],
            **score(dataset, cases, old),
        },
        "offline": score(dataset, cases, new),
        "changed": [
            key
            for key in new
            if (new[key]["status"], new[key]["findings"]) != (old[key]["status"], old[key]["findings"])
        ],
    }
    if reviews is not None:
        imported = load_reviews(dataset, Path(reviews))
        imported["judgments"] = [j for j in imported["judgments"] if j["id"] in new]
        result["reviews"] = imported
    if contextual:
        result["contextual"] = batch(dataset, cases, split, max_requests, send_to)
    return result
