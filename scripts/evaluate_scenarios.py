"""Reproduce v0.2 development contrasts offline. No held-out or human judgments."""

import argparse
import json
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path
from platform import python_version

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from commonlens import __version__
from commonlens.cli import write_json
from commonlens.data import load_dataset
from commonlens.experiment import compare, rank_changes
from commonlens.inspection import inspect_item
from commonlens.models import Options, item_text

# Authored expectations, including a relationship beyond the offline scanner's scope.
POSITIVES = {
    "support": "support",
    "choice": "choice",
    "treatment": "treatment",
    "only": "choice",
    "roll": "choice",
}
BENIGN = ("testimony", "negation", "counterspeech", "signup", "safety")
FRAGMENTS = ("support-fragment", "choice-fragment", "treatment-fragment")


def feed_scenarios(dataset):
    def mask(item_id, **labels):
        return replace(
            dataset, items=tuple(replace(x, **labels) if x.id == item_id else x for x in dataset.items)
        )

    # Retain the off-topic post to check that a shortage doesn't relax eligibility.
    narrow = replace(
        dataset, items=tuple(x for x in dataset.items if x.viewpoint == "keep_mornings" or x.topic != "hours")
    )
    scenarios = [
        ("default", dataset, "commonlens", Options()),
        ("relevance", dataset, "relevance", Options()),
        ("explore_0", dataset, "commonlens", Options(exploration=0)),
        ("explore_90", dataset, "commonlens", Options(exploration=0.9)),
        ("penalty_0", dataset, "commonlens", Options(hostility_penalty=0)),
        ("approval_100", dataset, "commonlens", Options(bridge_weight=1)),
        ("no_quality", mask("evening", quality=None), "commonlens", Options()),
        ("no_hostility", mask("memo", hostility=None), "commonlens", Options()),
        ("no_view", mask("evening", viewpoint="unspecified"), "commonlens", Options()),
        ("narrow", narrow, "commonlens", Options(source_cap=1)),
    ]
    rows = {}
    original = compare(dataset, k=4, policies=["commonlens"])["baseline"]["items"]
    for name, data, policy, options in scenarios:
        result = compare(data, k=4, options=options, policies=[policy])
        run = result["runs"][policy]
        reference = result["baseline"]["items"] if data is narrow else original
        rows[name] = {
            "dataset_fingerprint": result["dataset_fingerprint"],
            "text_fingerprints": {x["id"]: x["text_fingerprint"] for x in run["items"]},
            "request": result["request"],
            "order": [x["id"] for x in run["items"]],
            "reference": [x["id"] for x in reference],
            "changes": rank_changes(reference, run["items"]),
            "metrics": run["metrics"],
        }
    return rows


def inspection_scenarios(dataset):
    cases = {item.id: inspect_item(item) for item in dataset.items}
    statuses = Counter(report["status"] for report in cases.values())
    hits = [
        key
        for key, category in POSITIVES.items()
        if any(f["category"] == category for f in cases[key]["findings"])
    ]
    spans = [
        (item_text(item), span)
        for item in dataset.items
        for finding in cases[item.id]["findings"]
        for span in finding["spans"]
    ]
    valid = sum(
        0 <= s["start"] < s["end"] <= len(text) and text[s["start"] : s["end"]] == s["quote"]
        for text, s in spans
    )
    return {
        "dataset_fingerprint": dataset.fingerprint(),
        "expectations": {"positive": POSITIVES, "benign": BENIGN, "insufficient_context": FRAGMENTS},
        "counts": {
            "positive_category_detected": [len(hits), len(POSITIVES)],
            "benign_flagged": [sum(bool(cases[key]["findings"]) for key in BENIGN), len(BENIGN)],
            "fragment_abstentions": [
                sum(cases[key]["status"] == "insufficient_context" for key in FRAGMENTS),
                len(FRAGMENTS),
            ],
            "all_abstentions": [statuses["insufficient_context"], len(cases)],
            "failed": [statuses["failed"], len(cases)],
            "partial": [statuses["partial"], len(cases)],
            "valid_spans": [valid, len(spans)],
        },
        "missed": [key for key in POSITIVES if key not in hits],
        "assessments": cases,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", help="Optional JSON destination. Otherwise print to stdout.")
    args = parser.parse_args()
    result = {
        "version": __version__,
        "python_version": python_version(),
        "provenance": "Original synthetic development cases and authored expectations. No live inference or independent review.",
        "feed": feed_scenarios(load_dataset(ROOT / "examples/reading_room.json")),
        "inspection": inspection_scenarios(load_dataset(ROOT / "examples/reasoning.json")),
    }
    if args.output:
        write_json(args.output, result)
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
