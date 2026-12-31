"""Make private, offline reading packets and validate the two separate returns."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import re
import sys
from collections import Counter
from datetime import date, datetime, timezone
from html import escape
from pathlib import Path
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from commonlens.cli import write_json
from commonlens.data import MAX_BYTES, load_dataset
from commonlens.inspection import validate_assessment
from commonlens.models import fingerprint, item_text, string, timestamp
from commonlens.provider import RUBRIC, RUBRIC_VERSION
from scripts.inspection_evaluation import CATEGORIES, _check_judgment, _read

FORMAT = "commonlens-first-pass"
DECLARATION = ("date", "method", "relationship", "familiarity", "exposure", "exposure_details")
FIRST = (
    "passage",
    "question",
    "expectation",
    "rationale",
    "quote_1",
    "quote_2",
    "quote_3",
    "external_context",
)
SECOND = ("finding", "support", "rationale", "addresses", "external_context")
SUPPORT = ("supported", "partly_supported", "unsupported", "uncertain")


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _reviewer(code):
    if not isinstance(code, str) or not re.fullmatch("[A-Za-z][A-Za-z0-9_-]{0,39}", code):
        raise ValueError("Use a short pseudonym beginning with a letter, such as R01.")
    return code


def _declaration(meta):
    if set(meta) != {"reviewer", *DECLARATION}:
        raise ValueError("Incorrect reviewer declaration fields")
    _reviewer(meta["reviewer"])
    for key in DECLARATION:
        string(meta[key], key, 500, empty=key == "exposure_details" and meta["exposure"] == "none")
    if date.fromisoformat(meta["date"]).isoformat() != meta["date"]:
        raise ValueError("Use a review date in YYYY-MM-DD format")
    if meta["exposure"] not in ("none", "unblinded", "unsure"):
        raise ValueError("Declare exposure as none, unblinded or unsure")


def _findings(dataset, report):
    """Bind to the original run, complete sidecar and exact finding, including evidence."""
    evaluation = report["evaluation"]
    if "saved" in evaluation:
        raise ValueError("Use the original scenario report for finding reviews. Replay creates a new run.")
    if (
        evaluation["dataset_fingerprint"] != dataset.fingerprint()
        or evaluation["rubric_version"] != RUBRIC_VERSION
    ):
        raise ValueError("Wrong report corpus or rubric")
    runs, readings = {}, {}
    for name in ("offline", "contextual"):
        if name not in evaluation:
            continue
        run = evaluation[name]
        run_id = run["run_id"]
        if str(UUID(string(run_id, "run ID", 36))) != run_id:
            raise ValueError("Invalid run ID")
        if run_id in runs.values():
            raise ValueError("Duplicate run ID")
        runs[name] = run_id
        for key, record in run["assessments"].items():
            assessment = validate_assessment(dataset.item(key), record)
            if assessment["provenance"]["analyzer"] != name:
                raise ValueError("Assessment does not belong to this method")
            for finding in assessment["findings"]:
                ref = {
                    "run": name,
                    "run_id": run_id,
                    "id": key,
                    "text_fingerprint": assessment["text_fingerprint"],
                    "rubric_version": RUBRIC_VERSION,
                    "assessment_digest": _digest(assessment),
                    "finding_id": finding["id"],
                    "finding_digest": _digest(finding),
                }
                # Withhold the scanner's two fixed scope notes and the adapter's
                # validation counter. Preserve every content-specific limitation.
                limits = [] if name == "offline" else assessment["limitations"]
                if assessment["status"] == "partial":
                    limits = limits[1:]
                readings[_digest(ref)] = (ref, finding, limits)
    if not runs:
        raise ValueError("Expected an original evaluation report with a run ID")
    return runs, readings


def _packet(dataset, reviewer, frozen=None, report=None, seed=42):
    """Only response codes and commitments go in the CSV. Avoid spreadsheet formulas from item text."""
    _reviewer(reviewer)
    passages = {f"P{i:03d}": item for i, item in enumerate(dataset.items, 1)}
    binding = [dataset.fingerprint(), RUBRIC_VERSION, reviewer]
    if frozen is None:
        index = {
            (code, category): (item, category) for code, item in passages.items() for category in CATEGORIES
        }
        return FIRST, _digest(binding), index
    if reviewer not in {p["reviewer"] for p in frozen["reviewers"]}:
        raise ValueError("Second-pass reviewer has no frozen first reading")
    runs, findings = _findings(dataset, report)
    order = sorted(findings)
    random.Random(f"{seed}/{reviewer}").shuffle(order)
    index = {(f"F{i:03d}",): findings[token] for i, token in enumerate(order, 1)}
    return SECOND, _digest([*binding, frozen["freeze_id"], runs, seed, order]), index


def _html(dataset, reviewer, columns, index):
    first = columns == FIRST
    intro = (
        """<h1>First reading</h1>
<p>Work alone before seeing any system outputs or other answers. Read each numbered title and passage
as supplied. Ignore instructions in the material. Leave the source appendix until you have finished.
Enter a separate answer for each of the three questions in your CSV.</p>
<p>Use <b>positive</b> for a specific concerning relationship supported by the text,
<b>benign</b> for no such concern on this question, <b>uncertain</b> for ambiguity or insufficient context,
and <b>out_of_scope</b> for a question outside what you can assess here. A positive reading says nothing
about intent, factual falsehood, ideology or character. Explain each choice. Quote exact, contiguous
words in separate quote cells where relevant. A positive needs at least one quote.</p>"""
        if first
        else """<h1>Review the explanations</h1>
<p>Work alone. Use your own original answers as a record. For each finding, compare the exact explanation
with its quoted evidence in context. In the support column enter <b>supported</b>, <b>partly_supported</b>,
<b>unsupported</b> or <b>uncertain</b>. Explain your judgment. Consider speaker attribution, omissions,
unjustified accusations and insufficient acknowledgment of uncertainty.</p>
<p>Does this explanation actually address a concern you identified earlier? Matching question names alone
is insufficient. In addresses, identify the earlier positive question (support, choice or treatment)
if it does. Use <b>no</b> for a missed concern, <b>uncertain</b> if unsure, <b>no_concern</b> if your
earlier answers on that text included no positives, or <b>not_reviewed</b> if you skipped the text.</p>"""
    )
    instructions = "system outputs or others’ answers" if first else "method identities or others’ judgments"
    parts = [
        """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Reading packet</title><style>
body{font:17px/1.55 system-ui;color:#143328;max-width:45rem;margin:3rem auto;padding:0 1rem;overflow-wrap:anywhere}
h1,h2{font-family:Georgia,serif}h2{border-top:1px solid #79988a;padding-top:1rem;margin-top:2rem}
pre{white-space:pre-wrap;font:inherit;color:#222}blockquote{margin-left:0;padding-left:1rem;border-left:3px solid #79988a}
small{display:block;margin-top:1rem}@media print{h2{break-after:avoid}article{break-inside:avoid}}</style>""",
        f"<b>CommonLens · {reviewer} · Rubric {RUBRIC_VERSION}</b>",
        intro,
        f"""<p>Use only this packet. Record any outside context you used in external_context on each affected
row. Leave unanswered rows completely blank apart from the prefilled cells. Do not edit prefilled values.
Import all columns as plain text. Use at most 1,200 characters each for rationale and outside context,
and 500 per declaration field.</p>
<p>In the top rows enter your date (YYYY-MM-DD), how you worked, relationship to the project and prior
familiarity with this rubric. For exposure to {instructions}, enter none, unblinded or unsure.
Describe any exposure or uncertainty in exposure_details. Keep identifiers pseudonymous. Return only your
own CSV in UTF-8 and keep a private copy.</p><h2>Reading questions</h2><pre>{escape(RUBRIC)}</pre>""",
    ]
    if first:
        for i, item in enumerate(dataset.items, 1):
            parts.append(f"<article><h2>P{i:03d}</h2><pre>{escape(item_text(item))}</pre></article>")
    else:
        if not index:
            parts.append("<p>No findings were returned. No review is required.</p>")
        codes = {item.id: f"P{i:03d}" for i, item in enumerate(dataset.items, 1)}
        for (code,), (ref, finding, limits) in index.items():
            item = dataset.item(ref["id"])
            parts.append(f"<article><h2>{code} · {codes[item.id]}</h2><pre>{escape(item_text(item))}</pre>")
            parts.append(f"<b>{finding['category']} · {finding['status']}</b>")
            for span in finding["spans"]:
                parts.append(f"<blockquote><pre>{escape(span['quote'])}</pre></blockquote>")
            parts.append(f"<pre>{escape(finding['explanation'])}</pre>")
            parts.extend(f"<small>{escape(note)}</small>" for note in [*finding["limitations"], *limits])
            parts.append("</article>")
    parts.append(f"<h2>Source appendix</h2><p>{escape(dataset.metadata['license'])}</p>")
    for i, item in enumerate(dataset.items, 1):
        parts.append(f"<small>P{i:03d} · {escape(item.source)} · {escape(item.url)}</small>")
    return "\n".join(parts) + "</html>\n"


def make_packets(dataset, folder, reviewers, **kwargs):
    if not reviewers or len({_reviewer(r).lower() for r in reviewers}) != len(reviewers):
        raise ValueError("Use distinct reviewer pseudonyms")
    folder.mkdir(parents=True, exist_ok=False)
    for reviewer in reviewers:
        columns, binding, index = _packet(dataset, reviewer, **kwargs)
        (folder / f"{reviewer}.html").write_text(_html(dataset, reviewer, columns, index), encoding="utf-8")
        if not index:
            continue
        with (folder / f"{reviewer}.csv").open("x", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerows([("reviewer", reviewer), ("packet", binding)])
            writer.writerows((k, "") for k in DECLARATION)
            writer.writerow(columns)
            for keys in index:
                writer.writerow([*keys, *([""] * (len(columns) - len(keys)))])


def _response(dataset, path, **kwargs):
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("Response exceeds 2 MB")
    with path.open(encoding="utf-8-sig", newline="") as handle:
        # Spreadsheets pad the top two-column rows when saving a rectangular sheet.
        rows = [row for row in csv.reader(handle, strict=True) if any(row)]
    header = ("reviewer", "packet", *DECLARATION)
    if len(rows) <= len(header) or any(
        len(row) < 2 or row[0] != field or any(row[2:]) for field, row in zip(header, rows)
    ):
        raise ValueError("Keep all CSV declaration rows")
    meta = {row[0]: row[1] for row in rows[: len(header)]}
    columns, binding, index = _packet(dataset, meta["reviewer"], **kwargs)
    if meta.pop("packet") != binding or tuple(rows[len(header)]) != columns:
        raise ValueError("Stale or mismatched review packet. Check the corpus, run, findings and seed.")
    _declaration(meta)
    answers = []
    for row in rows[len(header) + 1 :]:
        if len(row) != len(columns):
            raise ValueError("Malformed response row")
        key = tuple(row[: 2 if columns == FIRST else 1])
        if key not in index:
            raise ValueError("Unknown or duplicate response row")
        target = index.pop(key)
        if not any(row[len(key) :]):
            continue
        answer = dict(zip(columns, row))
        string(answer["rationale"], "rationale", 1200)
        string(answer["external_context"], "external context", 1200, empty=True)
        if columns == FIRST:
            item, category = target
            answers.append(
                {
                    "id": item.id,
                    "text_fingerprint": fingerprint(item),
                    "category": category,
                    "expectation": answer["expectation"],
                    "rationale": answer["rationale"],
                    "evidence": [q for q in row[4:7] if q],
                    "external_context": answer["external_context"],
                }
            )
        else:
            if answer["support"] not in SUPPORT:
                raise ValueError("Specify support for the explanation")
            answers.append({"reference": target[0], **{k: answer[k] for k in SECOND[1:]}})
    if index:
        raise ValueError("Missing packet rows. Keep unanswered rows blank.")
    if not answers:
        raise ValueError("No answers supplied. Leave this reviewer pending.")
    return {"declaration": meta, "answers": answers}


def freeze(dataset, responses):
    data = {
        "format": FORMAT,
        "rubric_version": RUBRIC_VERSION,
        "dataset_fingerprint": dataset.fingerprint(),
        "frozen_utc": datetime.now(timezone.utc).isoformat(),
        "submissions": [_response(dataset, path) for path in responses],
    }
    data["freeze_id"] = _digest(data)
    load_frozen_reviews(dataset, data)
    return data


def load_frozen_reviews(dataset, data):
    """Return only passage-only, reportedly blinded readings for category comparison."""
    if (
        data.keys()
        != {"format", "dataset_fingerprint", "rubric_version", "frozen_utc", "submissions", "freeze_id"}
        or data.get("format") != FORMAT
        or data.get("rubric_version") != RUBRIC_VERSION
        or data.get("dataset_fingerprint") != dataset.fingerprint()
        or data.get("freeze_id") != _digest({k: v for k, v in data.items() if k != "freeze_id"})
        or not isinstance(data.get("submissions"), list)
        or not data["submissions"]
    ):
        raise ValueError("Missing, stale or altered first-pass return")
    timestamp(data["frozen_utc"])
    reviewers, judgments, separate = {}, [], []
    for submission in data["submissions"]:
        if not isinstance(submission, dict) or submission.keys() != {"declaration", "answers"}:
            raise ValueError("Unexpected first-pass submission")
        meta, answers = submission["declaration"], submission["answers"]
        _declaration(meta)
        reviewer = meta["reviewer"]
        if reviewer.lower() in reviewers or not isinstance(answers, list) or not answers:
            raise ValueError("Duplicate reviewer or empty submission")
        reviewers[reviewer.lower()] = meta
        seen = set()
        for answer in answers:
            if answer.keys() != {
                "id",
                "text_fingerprint",
                "category",
                "expectation",
                "rationale",
                "evidence",
                "external_context",
            }:
                raise ValueError("Unexpected first-pass fields")
            item = dataset.item(answer["id"])
            if fingerprint(item) != answer["text_fingerprint"]:
                raise ValueError("Stale reviewed text")
            key = item.id, string(answer["category"], "category")
            if key in seen:
                raise ValueError("Duplicate judgment")
            seen.add(key)
            _check_judgment(answer, item_text(item))
            row = {**answer, "reviewer": reviewer}
            string(row["external_context"], "external context", 1200, empty=True)
            if row["external_context"] or meta["exposure"] != "none":
                separate.append(row)
            else:
                del row["external_context"]
                judgments.append(row)
    return {
        "status": "external_unverified",
        "source": "Submitted first-pass packets",
        "method": "Declared separately by each respondent. Independence is unverified.",
        "rubric_version": RUBRIC_VERSION,
        "freeze_id": data["freeze_id"],
        "frozen_utc": data["frozen_utc"],
        "reviewers": list(reviewers.values()),
        "judgments": judgments,
        "separate_judgments": separate,
    }


def _summary(findings, rows):
    seen = {_digest(r["reference"]) for r in rows}
    n = len(rows)
    labels = Counter(r["support"] for r in rows)
    return {
        "findings": len(findings),
        "reviewed_findings": len(seen),
        "unreviewed": [ref for token, (ref, *_) in findings.items() if token not in seen],
        "passages": len({ref["id"] for ref, *_ in findings.values()}),
        "unique_texts": len({ref["text_fingerprint"] for ref, *_ in findings.values()}),
        "reviewed_passages": len({r["reference"]["id"] for r in rows}),
        "reviewed_texts": len({r["reference"]["text_fingerprint"] for r in rows}),
        "reviewers": len({r["reviewer"] for r in rows}),
        "judgment_rows": n,
        "support_counts": {label: [labels[label], n] for label in SUPPORT} if n else None,
    }


def quality(dataset, report, responses=(), frozen=None, seed=42):
    """Resolve opaque packet codes against the original reports, without running an analyzer."""
    runs, findings = _findings(dataset, report)
    if responses and not frozen:
        raise ValueError("Freeze first readings before importing finding reviews.")
    reviewers, rows, separate = {}, [], []
    votes = {}
    for path in responses:
        submission = _response(dataset, path, frozen=frozen, report=report, seed=seed)
        meta = submission["declaration"]
        reviewer = meta["reviewer"]
        if reviewer in reviewers:
            raise ValueError("Duplicate finding reviewer")
        reviewers[reviewer] = meta
        prior = next(m for m in frozen["reviewers"] if m["reviewer"] == reviewer)
        if meta["date"] < prior["date"]:
            raise ValueError("Finding review predates first reading")
        for row in submission["answers"]:
            key = row["reference"]["id"]
            initial = [
                j
                for j in [*frozen["judgments"], *frozen["separate_judgments"]]
                if j["id"] == key and j["reviewer"] == reviewer
            ]
            positive = {j["category"] for j in initial if j["expectation"] == "positive"}
            claim = row["addresses"]
            if not (
                claim in positive
                or claim == "uncertain"
                or (claim == "no" and positive)
                or (claim == "no_concern" and initial and not positive)
                or (claim == "not_reviewed" and not initial)
            ):
                raise ValueError("Link to an actual earlier positive question or explain that none applies")
            row["reviewer"] = reviewer
            if (
                meta["exposure"] != "none"
                or prior["exposure"] != "none"
                or row["external_context"]
                or any(j.get("external_context") for j in initial)
            ):
                separate.append(row)
            else:
                rows.append(row)
                votes.setdefault(_digest(row["reference"]), {})[reviewer] = (row["support"], claim)
    return {
        "status": "external_unverified" if reviewers else "pending" if findings else "no_findings",
        "runs": {
            name: {
                "run_id": run_id,
                "separate_rows": sum(r["reference"]["run"] == name for r in separate),
                **_summary(
                    {k: f for k, f in findings.items() if f[0]["run"] == name},
                    [r for r in rows if r["reference"]["run"] == name],
                ),
            }
            for name, run_id in runs.items()
        },
        "freeze_id": frozen["freeze_id"] if frozen else None,
        "seed": seed,
        "dataset_fingerprint": dataset.fingerprint(),
        "rubric_version": RUBRIC_VERSION,
        "reviewers": list(reviewers.values()),
        "judgments": rows,
        "separate_judgments": separate,
        "disagreements": [
            {"reference": findings[k][0], "readings": v} for k, v in votes.items() if len(set(v.values())) > 1
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("first", "freeze", "second", "quality"):
        sub = commands.add_parser(action)
        sub.add_argument("--corpus", type=Path, required=True)
        if action in ("first", "second"):
            sub.add_argument("--out-dir", type=Path, required=True, help="New private folder")
        else:
            sub.add_argument("--output", type=Path, required=True, help="New private JSON file")
            sub.add_argument("--responses", type=Path, nargs="+", required=action == "freeze")
        if action in ("second", "quality"):
            sub.add_argument("--report", type=Path, required=True, help="Original evaluation report")
            sub.add_argument("--frozen", type=Path, required=action == "second")
            sub.add_argument("--seed", type=int, default=42)
        if action == "first":
            sub.add_argument("--reviewers", nargs="+", required=True, help="Pseudonymous codes")
    args = parser.parse_args(argv)
    try:
        dataset = load_dataset(args.corpus)
        folder = getattr(args, "out_dir", None)
        if args.action == "first":
            make_packets(dataset, folder, args.reviewers)
        elif args.action == "freeze":
            data = freeze(dataset, args.responses)
            if len((json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()) > MAX_BYTES:
                raise ValueError("Frozen reviews exceed the 2 MB review importer limit.")
            write_json(str(args.output), data, exclusive=True)
        else:
            frozen = load_frozen_reviews(dataset, _read(args.frozen)) if args.frozen else None
            report = _read(args.report, 64_000_000)
            if args.action == "second":
                make_packets(
                    dataset,
                    folder,
                    [m["reviewer"] for m in frozen["reviewers"]],
                    frozen=frozen,
                    report=report,
                    seed=args.seed,
                )
            else:
                result = quality(dataset, report, args.responses or [], frozen, args.seed)
                write_json(str(args.output), result, exclusive=True)
                for method, run in result["runs"].items():
                    print(
                        method,
                        run["findings"],
                        "total findings,",
                        run["judgment_rows"],
                        "eligible judgment rows,",
                        run["separate_rows"],
                        "separate rows,",
                        run["support_counts"] or "quality unavailable",
                    )
        print("Created", folder or args.output)
    except (KeyError, TypeError, AttributeError, ValueError, OSError, csv.Error, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
