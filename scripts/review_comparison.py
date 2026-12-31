"""Compare each supplied reading with the same question on the same passage.

Judgment counts include attempted failures. A partial may have matching findings,
but only a completed scan can count as clear. No expectations are voted together.
"""

from collections import Counter, defaultdict

from commonlens.provider import RUBRIC_VERSION


def _observe(judgment, run):
    key, category = judgment["id"], judgment["category"]
    report = run["assessments"].get(key)
    if report is not None and (
        report["item_id"] != key
        or report["text_fingerprint"] != judgment["text_fingerprint"]
        or report["provenance"]["rubric_version"] != RUBRIC_VERSION
    ):
        raise ValueError("Assessment and review must refer to the same passage and rubric")
    reason = run["excluded"].get(key)
    if reason == "out_of_scope":
        # A v1 author's reference exclusion cannot disqualify a different reading.
        reason = None
    if judgment["expectation"] == "out_of_scope":
        reason = "judgment_out_of_scope"
    elif not reason and (report is None or report["status"] == "not_analyzed"):
        reason = "not_analyzed"
    return {
        **{
            field: judgment[field]
            for field in ("id", "text_fingerprint", "category", "reviewer", "expectation")
        },
        "status": report["status"] if report else None,
        "excluded": reason,
        "matching_findings": [f["id"] for f in report["findings"] if f["category"] == category]
        if report and not reason
        else [],
        "completed_empty": bool(report and report["status"] == "completed" and not report["findings"]),
    }


def _counts(rows):
    attempted = [r for r in rows if not r["excluded"]]
    states = Counter(r["status"] for r in attempted)
    totals = Counter(r["expectation"] for r in attempted)
    flags = Counter(r["expectation"] for r in attempted if r["matching_findings"])
    benign = [r for r in attempted if r["expectation"] == "benign"]
    n, b = len(attempted), len(benign)
    return {
        "judgments": n,
        "unique_texts": len({r["text_fingerprint"] for r in attempted}),
        "counts": {
            "positive_category_detected": [flags["positive"], totals["positive"]],
            "benign_flagged": [flags["benign"], b],
            "benign_clear": [
                sum(r["status"] == "completed" and not r["matching_findings"] for r in benign),
                b,
            ],
            "benign_empty": [sum(r["completed_empty"] for r in benign), b],
            "benign_abstentions": [sum(r["status"] == "insufficient_context" for r in benign), b],
            "benign_failed": [sum(r["status"] == "failed" for r in benign), b],
            "uncertain_flagged": [flags["uncertain"], totals["uncertain"]],
            "completed_empty": [sum(r["completed_empty"] for r in attempted), n],
            "all_abstentions": [states["insufficient_context"], n],
            "failed": [states["failed"], n],
            "partial": [states["partial"], n],
        },
    }


def _summary(rows, questions=()):
    result = _counts(rows)
    for field in ("reviewer", "category"):
        groups = defaultdict(list)
        for row in rows:
            groups[row[field]].append(row)
        result[f"by_{field}"] = {name: _counts(group) for name, group in groups.items()}
        if field == "reviewer" and questions:
            for reviewer, group in groups.items():
                result["by_reviewer"][reviewer]["by_category"] = {
                    question: _counts([row for row in group if row["category"] == question])
                    for question in questions
                }
    for question in questions:
        if question not in result["by_category"]:
            result["by_category"][question] = _counts([])
    return result


def _identity(row):
    return row["id"], row["reviewer"], row["category"]


def compare_reviews(cases, judgments, runs, *, questions=()):
    """Join selected, validated review rows to scored runs without changing either input."""
    readings = defaultdict(dict)
    reviewed = {j["id"] for j in judgments}
    for row in judgments:
        readings[row["id"], row["category"]][row["reviewer"]] = row["expectation"]
    result = {
        "judgments": len(judgments),
        "unique_texts": len({j["text_fingerprint"] for j in judgments}),
        "unreviewed_ids": [case["id"] for case in cases if case["id"] not in reviewed],
        "disagreements": [
            {"id": key, "category": category, "expectations": opinions}
            for (key, category), opinions in readings.items()
            if len(set(opinions.values())) > 1
        ],
        "runs": {},
    }
    shared = {_identity(j) for j in judgments}
    for name, run in runs.items():
        rows = [_observe(judgment, run) for judgment in judgments]
        result["runs"][name] = {**_summary(rows, questions), "cases": rows}
        shared.intersection_update(_identity(r) for r in rows if not r["excluded"])
    if len(runs) > 1:
        ids = {item for item, _, _ in shared}
        result["paired"] = {
            "ids": sorted(ids),
            "unmatched_ids": sorted(reviewed - ids),
            "runs": {
                name: _summary([r for r in run["cases"] if _identity(r) in shared], questions)
                for name, run in result["runs"].items()
            },
        }
        if questions:
            paired = result["paired"]
            paired.update(rows=[], unmatched_rows=[])
            for j in judgments:
                key = "rows" if _identity(j) in shared else "unmatched_rows"
                paired[key].append({k: j[k] for k in ("id", "reviewer", "category")})
    return result
