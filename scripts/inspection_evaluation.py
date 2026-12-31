"""Compare validated assessments with separate references and reviewer judgments."""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from commonlens import __version__
from commonlens.cli import write_json
from commonlens.data import MAX_BYTES, Dataset, json_loads, load_dataset
from commonlens.inspection import ANALYZER_VERSION, inspect_item, validate_assessment
from commonlens.models import fingerprint, item_text, string
from commonlens.provider import GENERATION_SETTINGS, PROMPT_VERSION, RUBRIC_VERSION, provider_info
from commonlens.session import decode_session, validate_session
from scripts.review_comparison import compare_reviews

GROUPS = ("explicit", "contextual")
RUNS = ("baseline", "offline", "contextual", "saved")
SPLITS = ("development", "reserved")
CATEGORIES = ("support", "choice", "treatment")
BASE_COMMIT = "125e36268f090bde5ba97fdb38ba5e5101bde4c5"


def _read(path: Path, limit=MAX_BYTES) -> dict:
    if path.stat().st_size > limit:
        raise ValueError(f"Evaluation input exceeds {limit:,} bytes")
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
        or manifest.keys() != {"schema_version", "origin", "review_status", "cases"}
        or manifest.get("origin")
        not in (
            "machine_authored_synthetic",
            "human_authored_synthetic",
            "user_supplied",
            "licensed",
            "author_permitted",
        )
        or manifest.get("review_status") != "unreviewed"
        or not isinstance(manifest.get("cases"), list)
    ):
        raise ValueError("Expected a v1 reference manifest with origin and unreviewed status")
    families, texts, ids = {}, {}, set()
    grouped = any(isinstance(row, dict) and "group" in row for row in manifest["cases"])
    required = {"id", "family", "category", "language", "split", "expectation", "rationale", "evidence"}
    if grouped:
        required.update(("group", "mechanism"))
    for case in manifest["cases"]:
        if not isinstance(case, dict) or case.keys() - {"scope"} != required:
            raise ValueError("Unexpected manifest case fields")
        if case.get("scope", "category") not in ("category", "item"):
            raise ValueError("Invalid reference scope")
        if grouped:
            if case["group"] not in GROUPS:
                raise ValueError("Case group must be explicit or contextual")
            string(case["mechanism"], "mechanism", 100)
        item = dataset.item(case["id"])
        if item.id in ids:
            raise ValueError("Duplicate manifest ID")
        ids.add(item.id)
        string(case["language"], "language", 32)
        family = string(case["family"], "family", 100)
        split = case["split"]
        if split not in SPLITS or families.setdefault(family, split) != split:
            raise ValueError("Invalid split or family spans multiple splits")
        if texts.setdefault(fingerprint(item), split) != split:
            raise ValueError("Identical text spans multiple splits")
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
        if row["reviewer"] != key[1]:
            raise ValueError("Trim whitespace from reviewer IDs")
        if key in seen or row["text_fingerprint"] != fingerprint(item):
            raise ValueError("Duplicate judgment or stale reviewed text")
        seen.add(key)
        _check_judgment(row, item_text(item))
    return {"status": "external_unverified", **data}


def _summarize(cases, assessments, texts):
    """Failed attempts stay in denominators. Clear requires completion and no in-scope flag."""
    positive, missed, benign, flagged = [], [], [], []
    states, benign_states = Counter(), Counter()
    uncertain, uncertain_flags, valid, spans = 0, 0, 0, 0
    for case in cases:
        key = case["id"]
        report = assessments[key]
        state = report["status"]
        states[state] += 1
        found = {finding["category"] for finding in report["findings"]}
        flagged_here = bool(found) if case.get("scope") == "item" else case["category"] in found
        if case["expectation"] == "positive":
            positive.append(key)
            if case["category"] not in found:
                missed.append(key)
        elif case["expectation"] == "benign":
            benign.append(key)
            if flagged_here:
                flagged.append(key)
            else:
                benign_states[state] += 1
        else:
            uncertain += 1
            uncertain_flags += flagged_here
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


def score(dataset, cases, assessments, *, missing=None):
    texts = {}
    included, excluded = [], {}
    for case in cases:
        key = case["id"]
        item = dataset.item(key)
        reason = _exclusion(case)
        if key not in assessments:
            excluded[key] = reason or (missing or {}).get(key, "not_saved")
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
    for field in ("category", "family", "split", "group", "mechanism"):
        if cases and field not in cases[0]:
            continue
        groups = defaultdict(list)
        for case in included:
            groups[case[field]].append(case)
        result[f"by_{field}"] = {
            name: _summarize(group, assessments, texts) for name, group in groups.items()
        }
    return {**result, "excluded": excluded, "assessments": assessments}


def replace_checkpoint(path: Path, data: dict):
    """The first checkpoint is exclusively created. Subsequent writes commit complete JSON."""
    with TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / "checkpoint.json"
        write_json(str(staged), data)
        staged.replace(path)


def batch(dataset, cases, split, limit, send_to, *, group=None, checkpoint=None):
    """Issue at most one request per selected item, without other context or automatic retries."""
    if type(limit) is not int or not 1 <= limit <= 60:
        raise ValueError("--max-requests must be an integer from 1 to 60")
    info = provider_info()
    if not info["ready"]:
        raise ValueError(info["error"] + " No requests sent.")
    eligible = [c for c in cases if not _exclusion(c)]
    selected = eligible[:limit]
    plan = {
        "destination": info["destination"],
        "model": info["model"],
        "fields": info["fields"],
        "corpus": dataset.metadata["id"],
        "dataset_fingerprint": dataset.fingerprint(),
        "split": split,
        "group": group,
        "planned_requests": len(selected),
        "max_requests": limit,
        "ids": [c["id"] for c in selected],
        "text_fingerprints": {c["id"]: fingerprint(dataset.item(c["id"])) for c in selected},
        "generation_settings": GENERATION_SETTINGS,
        "analyzer_version": ANALYZER_VERSION,
        "prompt_version": PROMPT_VERSION,
        "rubric_version": RUBRIC_VERSION,
    }
    print("Contextual evaluation plan", json.dumps(plan, indent=2), file=sys.stderr, flush=True)
    if send_to is None:
        print("Preview only. Add --send-to with the exact destination to run this batch.", file=sys.stderr)
        return {"status": "preview", "plan": plan}
    if not isinstance(send_to, str) or send_to != info["destination"]:
        raise ValueError("Consent must match the exact configured destination")

    start = monotonic()
    reports, timings, starts = {}, {}, {}
    skipped = {c["id"]: _exclusion(c) or "request_limit" for c in cases}
    skipped.update(dict.fromkeys(plan["ids"], "not_attempted"))
    live = {
        "status": "in_progress",
        "plan": plan,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "attempted_ids": [],
        "attempt_started_utc": starts,
        "attempt_seconds": timings,
        "assessments": reports,
        "excluded": skipped,
    }
    if checkpoint is not None:
        checkpoint = Path(checkpoint)
        write_json(str(checkpoint), live, exclusive=True)
    try:
        for case in selected:
            key = case["id"]
            if provider_info() != info:
                raise ValueError("Provider configuration changed. Stopped before sending another item.")
            starts[key] = datetime.now(timezone.utc).isoformat()
            live["attempted_ids"].append(key)
            skipped[key] = "unknown_outcome"
            if checkpoint:
                replace_checkpoint(checkpoint, live)
            before = monotonic()
            try:
                reports[key] = inspect_item(
                    dataset.item(key), language=case["language"], contextual=True, consent=send_to
                )
            finally:
                timings[key] = round(monotonic() - before, 4)
            del skipped[key]
            if checkpoint:
                replace_checkpoint(checkpoint, live)
        live["status"] = "executed"
    except KeyboardInterrupt:
        live["status"] = "interrupted"
    live["seconds"] = round(monotonic() - start, 4)
    if checkpoint:
        replace_checkpoint(checkpoint, live)
    return {**live, **score(dataset, cases, reports, missing=skipped)}


def _historical(examples, dataset, digest, cases):
    snapshot = _read(examples / "inspection_v02.json")
    if (
        snapshot.get("dataset_fingerprint") != dataset.fingerprint()
        or snapshot.get("manifest_fingerprint") != digest
        or snapshot.get("commit") != BASE_COMMIT
        or not isinstance(snapshot.get("assessments"), dict)
        or snapshot["assessments"].keys() != {x.id for x in dataset.items}
    ):
        raise ValueError("Frozen v0.2 run does not match the corpus and split manifest")
    old = {}
    for case in cases:
        key = case["id"]
        prior = validate_assessment(dataset.item(key), snapshot["assessments"][key])
        p = prior["provenance"]
        if (prior["version"], p["analyzer"], p["analyzer_version"]) != ("0.2.0", "offline", "1"):
            raise ValueError("Wrong baseline analyzer")
        old[key] = prior
    return {
        "commit": BASE_COMMIT,
        "python_version": snapshot["python_version"],
        **score(dataset, cases, old),
    }


def _saved(dataset, manifest, digest, cases, path, run):
    """Only validated sidecars are authoritative. Recompute all counts and ignore prior reviews."""
    saved = _read(path, 64_000_000)
    metadata = {}
    if "format" in saved:
        saved = validate_session(decode_session(path.read_bytes()))
        source = "session"
    elif "item_id" in saved:
        saved = {"assessments": {saved["item_id"]: saved}}
        source = "assessment"
    elif "commit" in saved:
        source = "snapshot"
        if (
            saved.get("dataset_fingerprint") != dataset.fingerprint()
            or saved.get("manifest_fingerprint") != digest
            or not isinstance(saved.get("assessments"), dict)
            or set(saved["assessments"]) != {item.id for item in dataset.items}
        ):
            raise ValueError("Snapshot must cover exactly this corpus and manifest")
        metadata = {key: string(saved.get(key), key, 100) for key in ("commit", "python_version")}
    elif "assessments" in saved:
        source = "contextual" if "plan" in saved else "assessment_map"
    else:
        report = saved.get("evaluation", saved)
        if not isinstance(report, dict):
            raise ValueError("Expected a scenario report")
        source = run or ("contextual" if "contextual" in report else "offline")
        saved = report.get(source)
    if run is not None and (run not in RUNS or run != source):
        raise ValueError("--saved-run selects a named method in a scenario report")
    if not isinstance(saved, dict) or not isinstance(saved.get("assessments"), dict):
        raise ValueError("Missing saved assessments. Check --saved-run and the input format.")
    languages = {c["id"]: c["language"] for c in manifest["cases"]}
    selected = {c["id"] for c in cases}
    reports, methods = {}, {}
    for key, value in saved["assessments"].items():
        report = validate_assessment(dataset.item(key), value)
        if report["language"] != languages[key]:
            raise ValueError("Saved assessment language differs from the manifest")
        provenance = report["provenance"]
        expected = {"baseline": "offline", "offline": "offline", "contextual": "contextual"}.get(source)
        if expected and provenance["analyzer"] != expected:
            raise ValueError("Saved run differs from its assessment provenance")
        if key in selected:
            reports[key] = report
            method = (report["version"], *sorted(provenance.items()))
            details = methods.setdefault(
                method, {"version": report["version"], "provenance": provenance, "ids": []}
            )
            details["ids"].append(key)
    skipped = {}
    if source == "contextual" and isinstance(saved.get("excluded"), dict):
        skipped = {
            k: why
            for k, why in saved["excluded"].items()
            if why in ("unknown_outcome", "not_attempted", "request_limit")
        }
    return {
        "source": source,
        **metadata,
        "methods": list(methods.values()),
        **score(dataset, cases, reports, missing=skipped),
    }


def evaluate(
    examples: Path,
    split="all",
    *,
    corpus=None,
    manifest=None,
    group=None,
    saved=None,
    saved_run=None,
    reviews=None,
    contextual=False,
    max_requests=5,
    send_to=None,
    checkpoint=None,
):
    if (corpus is None) != (manifest is None):
        raise ValueError("Supply --corpus and --manifest together")
    if split not in ("all", *SPLITS) or (group is not None and group not in GROUPS):
        raise ValueError("Unknown split or group")
    if type(contextual) is not bool or (not contextual and send_to is not None):
        raise ValueError("Sending requires explicit --contextual")
    if saved is not None and contextual:
        raise ValueError("Replay is offline. Run --saved separately from --contextual.")
    if saved_run is not None and saved is None:
        raise ValueError("--saved-run requires --saved")
    historical = corpus is None
    dataset = load_dataset(examples / "inspection_cases.json" if historical else corpus)
    manifest = _read(examples / "inspection_manifest.json" if historical else Path(manifest))
    check_manifest(dataset, manifest)
    digest = hashlib.sha256(json.dumps(manifest, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    selected = [
        c
        for c in manifest["cases"]
        if split in ("all", c["split"]) and (group is None or group == c.get("group"))
    ]
    if not selected:
        raise ValueError("No cases match that split and group. Check the manifest.")
    # The bundled v0.3 benchmark explicitly counted any finding as a benign flag.
    cases = [{**c, "scope": "item"} for c in selected] if historical else selected
    new = {c["id"]: inspect_item(dataset.item(c["id"]), language=c["language"]) for c in cases}
    result = {
        "version": __version__,
        "dataset_fingerprint": dataset.fingerprint(),
        "text_fingerprints": {key: assessment["text_fingerprint"] for key, assessment in new.items()},
        "manifest_fingerprint": digest,
        "manifest": {**manifest, "cases": selected},
        "split": split,
        "group": group,
        "default_reference_scope": "item" if historical else "category",
        "seed": None,
        "rubric_version": RUBRIC_VERSION,
        "analyzer_version": ANALYZER_VERSION,
        "prompt_version": PROMPT_VERSION,
        "offline": score(dataset, cases, new),
    }
    if historical:
        result["baseline"] = _historical(examples, dataset, digest, cases)
        old = result["baseline"]["assessments"]
        result["changed"] = [
            key
            for key in new
            if (new[key]["status"], new[key]["findings"]) != (old[key]["status"], old[key]["findings"])
        ]
    if reviews is not None:
        imported = load_reviews(dataset, Path(reviews))
        imported["judgments"] = [j for j in imported["judgments"] if j["id"] in new]
        result["reviews"] = imported
    if saved is not None:
        result["saved"] = _saved(dataset, manifest, digest, cases, Path(saved), saved_run)
    if contextual:
        result["contextual"] = batch(
            dataset, cases, split, max_requests, send_to, group=group, checkpoint=checkpoint
        )
        if result["contextual"]["status"] == "preview":
            return result
    runs = {key: result[key] for key in RUNS if key in result}
    if reviews is not None:
        result["review_comparison"] = compare_reviews(cases, imported["judgments"], runs)
    if saved is not None or contextual:
        other = "saved" if saved is not None else "contextual"
        excluded = runs["offline"]["excluded"] | runs[other]["excluded"]
        matched = [c for c in cases if c["id"] not in excluded]
        texts = {c["id"]: item_text(dataset.item(c["id"])) for c in matched}
        result["paired_reference"] = {
            "ids": list(texts),
            "excluded": excluded,
            **{name: _summarize(matched, runs[name]["assessments"], texts) for name in ("offline", other)},
        }
    # A reading session may combine manual, offline and different model assessments.
    # Never compare disjoint subsets as if every method had attempted the same texts.
    if saved is not None and len(result["saved"]["methods"]) > 1:
        for method in result["saved"]["methods"]:
            common = [c for c in matched if c["id"] in method["ids"]]
            method["paired_reference"] = {
                name: _summarize(common, runs[name]["assessments"], texts) for name in ("offline", "saved")
            }
            if reviews is not None:
                judgments = [j for j in imported["judgments"] if j["id"] in method["ids"]]
                selected_cases = [c for c in cases if c["id"] in method["ids"]]
                method["review_comparison"] = compare_reviews(
                    selected_cases, judgments, {name: runs[name] for name in ("offline", "saved")}
                )
    return result
