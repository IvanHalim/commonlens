"""Reproduce CommonLens feed and inspection scenarios. Offline unless explicitly authorized."""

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
from scripts.inspection_evaluation import GROUPS, RUNS, SPLITS, evaluate, replace_checkpoint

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
    """Vary one input at a time on the reading-room fixture."""

    def relabel(ids, **labels):
        return replace(
            dataset, items=tuple(replace(x, **labels) if x.id in ids else x for x in dataset.items)
        )

    # Retain the off-topic post to check that a shortage doesn't relax eligibility.
    mornings = {x.id for x in dataset.items if x.topic == "hours" and x.viewpoint == "keep_mornings"}
    river = {x.id for x in dataset.items if x.source == "River Post"}
    narrow = replace(dataset, items=tuple(x for x in dataset.items if x.id in mornings or x.topic != "hours"))
    scenarios = [
        ("default", dataset, "commonlens", Options()),
        ("relevance", dataset, "relevance", Options()),
        ("explore_0", dataset, "commonlens", Options(exploration=0)),
        ("explore_90", dataset, "commonlens", Options(exploration=0.9)),
        ("penalty_0", dataset, "commonlens", Options(hostility_penalty=0)),
        *[
            (f"approval_{pct}", dataset, "commonlens", Options(bridge_weight=pct / 100))
            for pct in (0, 15, 20, 100)
        ],
        ("no_quality", relabel({"evening"}, quality=None), "commonlens", Options()),
        ("no_hostility", relabel({"memo"}, hostility=None), "commonlens", Options()),
        ("no_view", relabel({"evening"}, viewpoint="unspecified"), "commonlens", Options()),
        ("no_morning_quality", relabel(mornings, quality=None), "commonlens", Options()),
        ("no_river_hostility", relabel(river, hostility=None), "commonlens", Options()),
        ("inflate_rumor", relabel({"rumor"}, quality=1.0), "commonlens", Options()),
        ("penalize_anger", relabel({"anger"}, hostility=1.0), "commonlens", Options()),
        ("narrow_default", narrow, "commonlens", Options()),
        ("narrow", narrow, "commonlens", Options(source_cap=1)),
    ]
    rows = {}
    references = {}
    for name, data, policy, options in scenarios:
        result = compare(data, k=4, options=options, policies=[policy])
        run = result["runs"][policy]
        if name in ("default", "narrow_default"):
            references[name] = (data, run["items"], result["dataset_fingerprint"])
        reference_run = "narrow_default" if name == "narrow" else "default"
        source, reference, fingerprint = references[reference_run]
        current = {x.id: x for x in data.items}
        rows[name] = {
            "dataset_fingerprint": result["dataset_fingerprint"],
            "text_fingerprints": {x["id"]: x["text_fingerprint"] for x in run["items"]},
            "request": result["request"],
            "order": [x["id"] for x in run["items"]],
            "evening_rank": next((x["rank"] for x in run["items"] if x["id"] == "evening"), None),
            "reference_run": reference_run,
            "reference_fingerprint": fingerprint,
            "reference": [x["id"] for x in reference],
            "removed_ids": [x.id for x in source.items if x.id not in current],
            "label_changes": [
                {
                    "id": x.id,
                    "field": field,
                    "before": getattr(x, field),
                    "after": getattr(current[x.id], field),
                }
                for x in source.items
                if x.id in current
                for field in ("quality", "hostility", "viewpoint")
                if getattr(x, field) != getattr(current[x.id], field)
            ],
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
            "benign_clear": [
                sum(cases[key]["status"] == "completed" and not cases[key]["findings"] for key in BENIGN),
                len(BENIGN),
            ],
            "benign_abstentions": [
                sum(cases[key]["status"] == "insufficient_context" for key in BENIGN),
                len(BENIGN),
            ],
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


def _study_summary(evaluation, stream):
    def row(label, counts):
        values = []
        for key, (n, d) in counts.items():
            name = "category matches" if key == "positive_category_detected" else key.replace("_", " ")
            values.append(name + (f" {n}/{d}" if d else " unavailable"))
        print(label, " · ".join(values), file=stream)

    sample = evaluation["composition"]
    print(
        f"{sample['passages']} passages · {sample['unique_texts']} unique texts · "
        f"{sample['documents']} documents · {sample['sources']} sources · {sample['contexts']} contexts",
        file=stream,
    )
    for name in RUNS:
        if name not in evaluation:
            continue
        run = evaluation[name]
        row(name, run["counts"])
        row("  Passages with a finding", run["by_category"])
        print("  Findings", run["findings"], "· flagged IDs", json.dumps(run["flagged_ids"]), file=stream)
        if run["excluded"]:
            print("  Excluded", json.dumps(run["excluded"]), file=stream)
    if "contextual" not in evaluation:
        print("No new contextual requests. See contextual_plan for the offline proposal.", file=stream)
    coverage = evaluation["review_coverage"]
    print(
        f"First pass · {coverage['judgments']} judgments · {coverage['reviewers']} reviewers · "
        f"{coverage['passages']} passages · {coverage['unique_texts']} unique texts · "
        f"{coverage['separate_judgments']} separate judgments",
        file=stream,
    )
    print("Human finding quality is unavailable here. See the separate second-pass report.", file=stream)
    review = evaluation["review_comparison"]
    if not review:
        print("No eligible judgments. Category matches and benign flags are unavailable.", file=stream)
        return
    print(
        "Unverified readings · category matches only · disagreements",
        len(review["disagreements"]),
        file=stream,
    )
    for name, run in review["runs"].items():
        row(name, run["counts"])
        for field in ("by_category", "by_reviewer"):
            for label, group in run[field].items():
                row("  " + json.dumps(label), group["counts"])
    if "paired" in review:
        paired = review["paired"]
        print(
            "Paired rows",
            len(paired["rows"]),
            "· unmatched rows",
            len(paired["unmatched_rows"]),
            "· unmatched IDs",
            json.dumps(paired["unmatched_ids"]),
            file=stream,
        )
        for name, run in paired["runs"].items():
            row("  Matched " + name, run["counts"])


def summary(result, stream):
    def row(name, group):
        counts = group["counts"]
        fields = (
            "positive_category_detected",
            "benign_flagged",
            "benign_clear",
            "benign_abstentions",
            "all_abstentions",
            "failed",
            "partial",
            "valid_spans" if "valid_spans" in counts else "benign_empty",
        )
        values = [f"{counts[field][0]}/{counts[field][1]}" for field in fields]
        print(f"{name:<18}" + "".join(f"{value:>8}" for value in values), file=stream)

    print(result["provenance"], file=stream)
    if result["evaluation"]["manifest"]["schema_version"] == 2:
        _study_summary(result["evaluation"], stream)
        return
    feed = result["feed"]
    ranks = [
        f"{feed[k]['request']['options']['bridge_weight']:.2f} → {feed[k]['evening_rank'] or 'out'}"
        for k in ("approval_0", "default", "approval_15", "approval_20", "approval_100")
    ]
    print("Approval weight → evening rank in four slots  " + " · ".join(ranks), file=stream)
    print("Match counts the expected category. Flag and clear cover benign cases.", file=stream)
    print("The two abstention columns cover benign cases and all attempted cases.", file=stream)
    print("Run                  Match    Flag   Clear  Benign     All  Failed Partial   Spans", file=stream)
    row("Legacy fixtures", result["inspection"])
    evaluation = result["evaluation"]
    mixed = len(evaluation.get("saved", {}).get("methods", [])) > 1
    details = []
    for key, title in (
        ("baseline", "v0.2 offline"),
        ("offline", f"v{__version__} offline"),
        ("saved", "Saved (mixed)" if mixed else "Saved"),
        ("contextual", "Contextual"),
    ):
        if key not in evaluation:
            continue
        run = evaluation[key]
        row(title, run)
        for group in ("by_group", "by_split", "by_category"):
            for name, group_result in run.get(group, {}).items():
                row(f"  {name}", group_result)
        for field, label in (("missed", "Missed category"), ("flagged", "Benign flags")):
            if run[field]:
                details.append(f"{title} · {label}  " + json.dumps(run[field]))
        if run["excluded"] and (
            key != "offline" or run["excluded"] != evaluation.get("baseline", {}).get("excluded")
        ):
            label = "Offline" if key == "baseline" else title
            for reason in sorted(set(run["excluded"].values())):
                ids = [case_id for case_id, why in run["excluded"].items() if why == reason]
                details.append(f"{label} · Excluded ({reason})  " + json.dumps(ids))
    if "paired_reference" in evaluation:
        row("Offline matched", evaluation["paired_reference"]["offline"])
    if details:
        print(*details, sep="\n", file=stream)
    if "reviews" in evaluation:
        review = evaluation["review_comparison"]
        print(
            f"Unverified judgments {review['judgments']} · distinct texts {review['unique_texts']} · "
            f"disagreements {len(review['disagreements'])}",
            file=stream,
        )
        print("Source as supplied", json.dumps(evaluation["reviews"]["source"]), file=stream)
        print(
            "Review counts apply per question. Empty counts wholly empty completed benign scans.", file=stream
        )
        print(
            "Run                  Match    Flag   Clear  Benign     All  Failed Partial   Empty", file=stream
        )
        for key, run in review["runs"].items():
            row(key, run)
        if "paired" in review:
            paired = review["paired"]
            print(
                f"Shared reviewed IDs {len(paired['ids'])} · unmatched {len(paired['unmatched_ids'])}",
                file=stream,
            )
            if paired["unmatched_ids"]:
                for key, run in paired["runs"].items():
                    row(f"  Matched {key}", run)
    print("See JSON for family counts, case IDs, reference evidence and validated assessments.", file=stream)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="New JSON destination. Required for live checkpoints.")
    parser.add_argument("--corpus", type=Path, help="Supplied dataset JSON or CSV. Pair with --manifest.")
    parser.add_argument(
        "--manifest", type=Path, help="Reference (v1) or unlabelled (v2) manifest for --corpus"
    )
    parser.add_argument("--group", choices=GROUPS, help="Select one evaluation group in a grouped manifest")
    parser.add_argument("--saved", type=Path, help="Re-score saved assessments offline")
    parser.add_argument("--saved-run", choices=RUNS, help="Run to extract from a previous scenario report")
    parser.add_argument(
        "--split", choices=("all", *SPLITS), default="all", help="Filter new inspection cases"
    )
    parser.add_argument(
        "--reviews", type=Path, help="Local review JSON. Kept separate from synthetic expectations."
    )
    parser.add_argument(
        "--contextual",
        action="store_true",
        help="Preview an optional model batch. Sending requires provider configuration and --send-to.",
    )
    parser.add_argument(
        "--max-requests", type=int, default=5, help="Hard limit for one batch, 1–60 (default 5)"
    )
    parser.add_argument(
        "--send-to", metavar="URL", help="Authorize this batch for the exact configured endpoint"
    )
    args = parser.parse_args(argv)
    try:
        if args.send_to is not None and not args.output:
            raise ValueError("Provide a new --output file to checkpoint this batch. No requests sent.")
        if args.output and args.output.exists():
            raise ValueError("Choose a new --output file to preserve prior work. No requests sent.")
        evaluation = evaluate(
            ROOT / "examples",
            args.split,
            corpus=args.corpus,
            manifest=args.manifest,
            group=args.group,
            saved=args.saved,
            saved_run=args.saved_run,
            checkpoint=args.output,
            reviews=args.reviews,
            contextual=args.contextual,
            max_requests=args.max_requests,
            send_to=args.send_to,
        )
        live = evaluation.get("contextual")
        if live and live["status"] == "preview":
            return 0
        result = {
            "version": __version__,
            "python_version": python_version(),
            "provenance": (
                f"Reference manifest · {evaluation['manifest']['origin']} · unreviewed. "
                "Category matches and exact spans do not validate interpretations."
            ),
            "evaluation": evaluation,
        }
        if evaluation["manifest"]["schema_version"] == 2:
            result["provenance"] = (
                f"Unlabelled passages · {evaluation['manifest']['origin']} · no authored references. "
                "Exact spans check quote alignment. Interpretation quality requires human review."
            )
        else:
            result["feed"] = feed_scenarios(load_dataset(ROOT / "examples/reading_room.json"))
            result["inspection"] = inspection_scenarios(load_dataset(ROOT / "examples/reasoning.json"))
        if live:
            replace_checkpoint(args.output, result)
        elif args.output:
            write_json(str(args.output), result, exclusive=True)
        else:
            print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
        summary(result, sys.stdout if args.output else sys.stderr)
        if live and live["status"] == "interrupted":
            print(
                "Interrupted. Completed assessments are saved. Check excluded IDs before any further calls.",
                file=sys.stderr,
            )
            return 130
        return int(bool(live and (live["counts"]["failed"][0] or live["counts"]["partial"][0])))
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
