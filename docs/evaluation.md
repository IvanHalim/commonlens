# Reproduce the inspection comparison

Use Python 3.10 or later in the source checkout or extracted ZIP. The [public reading workflow](public_reading.md) covers validation, first readings, authorized inference, replay and review of the explanations. See [sampling](sampling.md) for the inclusion rule, omissions and rights, and [coverage](coverage.md) for observed results.

## Public reading sample

Reproduce the offline assessment of all 32 [passages](../examples/public_reading.json) using their [unlabelled manifest](../examples/public_manifest.json). Choose a fresh output path. Omit `--output` to write JSON to stdout and the summary to stderr.

```bash
python scripts/evaluate_scenarios.py \
  --corpus examples/public_reading.json --manifest examples/public_manifest.json \
  --max-requests 32 --output outputs/public-offline.json
```

This sends nothing. The cap sizes a proposed batch in `evaluation.contextual_plan`. Its destination, model and estimated cost are null. The offline command ignores provider configuration. A separate `--contextual` preview reads local settings, prints the selected IDs and fingerprints and sends nothing. A missing configuration leaves a preview incomplete. Actual transmission requires a configured provider, explicit destination consent and a fresh checkpoint path. Review the [batch procedure](#optional-model-batch) first.

### Unlabelled manifests

Supply an ordinary [dataset](data_contract.md) and a UTF-8 JSON manifest of at most 2 MB each. Schema version 2 contains no expectations, categories, evidence or reviewer answers.

- Set integer `schema_version` to 2, `origin` to `licensed`, `author_permitted` or `user_supplied`, and `review_status` to `unreviewed`. Include a nonempty `selection` description, the full validated `dataset_fingerprint` and a `cases` array covering each item once.
- Each case has `id`, `language`, `context`, `document_id`, `family`, `split`, `text_fingerprint`, `provenance` and `rights`. Use `development` or `reserved` for the split. Keep the same document, identical wording, syndications and near-duplicates together in one family and split. The evaluator checks document, text and family consistency. Identifying related publications requires source review. Only declared English (`en`) is supported.
- Use `dataset.fingerprint()` and `commonlens.models.fingerprint(item)` after loading the dataset. The passage hash covers the validated title, two newlines and body. The full manifest hash covers its parsed JSON, serialized with sorted keys and `ensure_ascii=False` and hashed as UTF-8 with SHA-256. Keep the inputs frozen.
- `provenance` includes `title`, `published` and `url` matching the item, `retrieved` as YYYY-MM-DD, `boundaries`, `attribution`, `omissions` and `normalization`. For a supplied file with no item URL, put the file reference in `provenance.url`. Document any edits explicitly. Never use a retrieval date to fill an unknown publication date.
- `rights` records a nonempty `basis` and three independent booleans. Validation requires `local_storage`. Keep everything without `public_release` outside tracked files and packages. The batch omits cases without `provider_transfer` before applying the request cap. These are declarations. Verify them for the intended use, provider and destination.

### Operational results

The real-material report contains only the selected evaluation and its provenance. Look up IDs in the corpus, `evaluation.manifest.cases` and `evaluation.offline.assessments`. The [saved run](../examples/results/public_offline.json) preserves the actual timing and run ID. Fresh runs get fresh IDs and timings. `code_commit` identifies the frozen scanner, rubric and adapter source at v0.4. The report also records the running package and Python versions.

- `composition` separates passage IDs, distinct title/body fingerprints, documents, sources and contexts. Its breakdowns count passages. `rights_exclusions` lists withheld uses within the selected sample. Acquisition exclusions are documented in [sampling](sampling.md).
- Each `counts` pair has a numerator and denominator. **Zero denominator means unavailable.** Status and flag counts use in-scope attempts with a known result, including failures. Only `completed` scans with no findings count as `completed_empty`. `by_category` counts each attempted passage once per question with a finding. `findings` counts individual observations. `valid_spans` checks exact quote alignment across retained spans. None of these counts measures interpretation quality.
- `paired_operations` compares methods on the same available attempts and lists exclusions. A failed or partial sidecar remains in the comparison. Skips and calls interrupted with unknown outcome stay identifiable outside the denominators.
- `reference_metrics` is null. Without eligible first-pass readings, `review_comparison` is also null. `review_coverage` counts distinct contributing reviewer IDs, passages, texts and judgment rows, with separate readings counted apart. The packet importer retains unblinded, unsure-exposure and external-context judgments separately. A missing answer contributes no judgment. An explicit `uncertain` answer remains a judgment.
- `finding_quality` remains null in this report. Use the separate [finding review](review.md) against the **original** report to measure human support for explanations and retain unreviewed findings. Replayed or regenerated reports cannot stand in for the original run when importing those responses.

## Synthetic regressions

The following compares fresh offline assessments with a saved v0.2 run and demonstrates how to import disagreements. All 20 letters and all nine judgments in this example are **fabricated**. No independent interpretation judgments were collected.

```bash
python scripts/evaluate_scenarios.py \
  --corpus examples/reading_cases.json --manifest examples/reading_manifest.json \
  --saved examples/reading_v02.json --reviews examples/reading_reviews.json \
  --output outputs/reading-v04.json
```

To reproduce the earlier noticeboard comparison, use the default inputs.

```bash
python scripts/evaluate_scenarios.py --output outputs/scenarios.json
```

Both commands run offline even when credentials exist. They print a summary and save UTF-8 JSON. Choose a fresh output path for each run. For offline runs, omit `--output` to send JSON to stdout and the summary to stderr. See [measured results](coverage.md) and [notebook 04](../notebooks/04_feed_and_inspection.ipynb).

### Supplied material

For a new collection without authored references, use [unlabelled manifests](#unlabelled-manifests). The version 1 format below requires authored judgments.

Provide both `--corpus` (an ordinary [dataset](data_contract.md) in JSON or CSV) and `--manifest` (UTF-8 JSON), each at most 2,000,000 bytes. The [letters](../examples/reading_cases.json) and [their manifest](../examples/reading_manifest.json) illustrate the format. New collections require no historical baseline. Omit `--saved` and `--reviews` when those inputs are unavailable. Keep private data outside the project. Verify permission to use the passages. Before any model request, check that permission also covers transmission. Describe rights, context and omissions in dataset metadata or item notes.

- The manifest contains integer `schema_version` 1, `origin`, `review_status` of `unreviewed` and one entry per item in `cases`. Use `machine_authored_synthetic`, `human_authored_synthetic`, `user_supplied`, `author_permitted` or `licensed` for the origin. These are declarations. Keep independent readings in a separate file.
- Each entry has `id`, `language`, `family`, `split` (`development` or `reserved`), `category`, `expectation`, `rationale` and `evidence`. The last four follow the [judgment rules](#importing-judgments). Optional `scope` defaults to `category`. Use `item` only when a benign or uncertain reference covers the whole passage across questions.
- Optionally include both `group` and `mechanism` on **every** row. Group `explicit` asks whether the scanner handles fresh wording within its four patterns. Group `contextual` tests broader relationships such as pressure across paragraphs. A mechanism may recur in multiple splits. Keep drafts, paraphrases and their benign contrasts in the same family and split.
- Filter with `--split development`, `--split reserved`, `--group explicit` or `--group contextual`. Group selection alone never enables inference. Only declared English (`en`) is supported. The analyzer does no language detection. Code-switching has no separate performance estimate.

### What was frozen

The [noticeboard](../examples/inspection_cases.json) is an ordinary dataset. Its [manifest](../examples/inspection_manifest.json) holds the machine-authored references. A separate writing pass produced both files without running the scanner. No human reviewer supplied judgments. We grouped related wording and paired contrasts by family and fixed the split before tuning. The development split has 35 in-scope items and two scope checks. The reserved split has 17 items from six other families. It targets relationships beyond the literal patterns, so differences between splits also reflect differences in difficulty.

We ran the unmodified v0.2 checkout at `125e36268f090bde5ba97fdb38ba5e5101bde4c5` on all 54 items and saved [its assessments](../examples/inspection_v02.json) before scanner edits. The rule changes used development passages and results. We examined reserved items and scores for reporting after freezing the scanner. All published families are now exposed. Use new families for a future comparison. This procedure provides no independent human validation.

The new Workshop letters use ten separately grouped pairs, including new families within the explicit patterns. Their wording and split were fixed before scoring. Neither the scanner nor the model prompt was tuned on them. All of these cases are now exposed. The [second snapshot](../examples/reading_v02.json) runs the actual v0.2 implementation on the new letters for comparison.

The evaluator checks the full dataset and manifest fingerprints, assessment IDs, languages, text fingerprints and evidence for each snapshot. To independently reproduce both snapshots in a Git checkout with the old commit, run the following from the repository root. It reads the current examples using the old implementation in a temporary directory.

```bash
root="$PWD"
old=$(mktemp -d)
git archive 125e36268f090bde5ba97fdb38ba5e5101bde4c5 | tar -x -C "$old"
(cd "$old" && python -S - "$root/examples" <<'PY'
import json, sys
from pathlib import Path
from commonlens.data import load_dataset
from commonlens.inspection import inspect_item

folder = Path(sys.argv[1])
for name in ("inspection", "reading"):
    data = load_dataset(folder / f"{name}_cases.json")
    cases = json.loads((folder / f"{name}_manifest.json").read_text("utf-8"))["cases"]
    snapshot = json.loads((folder / f"{name}_v02.json").read_text("utf-8"))
    assert data.fingerprint() == snapshot["dataset_fingerprint"]
    actual = {c["id"]: inspect_item(data.item(c["id"]), language=c["language"]) for c in cases}
    assert actual == snapshot["assessments"]
    print(name, len(actual), "assessments match")
PY
)
```

### Reading the report

- Version 1 reports include `feed` and `inspection` for the original reading room and 13 regression examples. `evaluation` holds the selected manifest rows, full input fingerprints, text fingerprints, versions, `offline` and any `saved` or `contextual` run. The default noticeboard comparison also includes the frozen `baseline` and `changed` IDs. No random sampling or seed is used.
- Each run has validated `assessments` keyed by ID, `excluded` reasons, `counts`, `missed` positive IDs and `flagged` benign IDs. Breakdowns use `by_category`, `by_family`, `by_split` and, where supplied, `by_group` and `by_mechanism`. Look up full passages by ID in the corpus.
- Counts are numerator and denominator pairs. A positive matches if a retained finding has the expected category. A benign or uncertain flag requires an observation within the reference scope. Only a completed assessment with no in-scope finding counts as `benign_clear`. For historical comparability, the default noticeboard references retain the original whole-item flag rule. The report names the default scope.
- Abstentions, failures and partial results use all in-scope attempts as their denominator. Failed attempts remain in positive and benign denominators. Partial results contribute only retained findings. The span denominator counts each retained quote once. A zero denominator means nothing was available to check.
- Unsupported language, requests for external verification, skipped cases and unresolved attempts remain outside scored denominators. `paired_reference` compares offline with saved or contextual results on shared attempted IDs only. It records the excluded IDs as well. Uncertainty in a reference and an analyzer's decision to abstain are separate observations.

## Replaying saved assessments

Use `--saved` to recompute counts from validated outputs offline. The evaluator also runs a fresh offline comparison. Replay and live mode are mutually exclusive. To use assessments from a reading session, export its dataset as well and pair that dataset with your manifest.

```bash
python scripts/evaluate_scenarios.py --corpus /path/to/dataset.json \
  --manifest /path/to/manifest.json --saved /path/to/commonlens-session.json \
  --reviews /path/to/judgments.json --output outputs/replay.json
```

The replay input can be a validated session (5 MB limit), a single assessment, an object containing `assessments` keyed by ID, a snapshot, a batch checkpoint or a previous scenario report (64 MB replay limit). For reports, the default method is `contextual` when present and `offline` otherwise. Use `--saved-run baseline`, `--saved-run saved`, `--saved-run offline` or `--saved-run contextual` to choose a named run.

The evaluator validates each sidecar against the supplied item's ID, declared language, current title and body, exact spans and rubric. Unknown IDs and stale text fail the import. Missing sidecars are excluded. Prior scores and review summaries are ignored. Version 2 scenario reports and checkpoints must match the full dataset and manifest fingerprints. Replay retains the selected original run ID when present. Snapshots with a commit also require complete ID coverage. Retain the original file for batch timings, endpoint and settings. Replay preserves the sidecars, including notes and disputes, so keep these reports private.

A session can contain different software versions, analyzers and models. Inspect `saved.methods` for the IDs and provenance of each. A mixed total describes that collection only. Each method in a mixed collection gets its own comparison against fresh offline assessments on the same passages.

## Importing judgments

For the public study, pass `--reviews outputs/review-v05/frozen.json` after following the [packet workflow](review.md). Each reviewer records their method and exposure. Keep all respondent information and reports containing it private. The original direct JSON format below also remains available for historical comparisons. It lacks the packet declarations and freeze record.

The [example file](../examples/reading_reviews.json) uses fictional reviewer IDs for testing. For an actual study, import only judgments people supplied. Record their source, collection method, independence, blinding and any exposure to the scanner or expectations. Use pseudonymous reviewer IDs and permissioned material. Store the review file privately. The report includes selected judgments and their rationales.

```bash
python scripts/evaluate_scenarios.py --reviews /path/to/judgments.json --output outputs/reviewed.json
```

Supply one UTF-8 JSON object up to 2 MB with exactly these keys.

| Field | Value |
|---|---|
| `source` | Nonempty description of where the readings came from, up to 500 characters |
| `method` | How the judgments were collected, up to 1,200 characters |
| `rubric_version` | String `"1"` for the [inspection rubric](inspection.md) |
| `judgments` | Nonempty array of objects with all fields below |

| Judgment field | Value |
|---|---|
| `id`, `text_fingerprint` | Exact case ID and corresponding digest from `evaluation.text_fingerprints` |
| `reviewer` | Stable identifier up to 100 characters |
| `category` | `support`, `choice` or `treatment` |
| `expectation` | `positive`, `benign`, `uncertain` or `out_of_scope` |
| `rationale` | Reviewer explanation, including relevant speaker attribution, up to 1,200 characters |
| `evidence` | Array of verbatim substrings of the full title and body. At least one is required for a positive judgment. |

Each item, reviewer and category combination may occur once. The evaluator preserves the selected judgments, including uncertainty, source and collection method, in `evaluation.reviews` with status `external_unverified`. A file cannot establish authorship or independence.

Read `evaluation.review_comparison` separately from the unreviewed reference scores.

- `judgments` counts rows and `unique_texts` counts distinct title/body fingerprints. `unreviewed_ids` and per-row exclusions keep missing observations visible. `disagreements` lists different expectations for the same ID and question without choosing a winner.
- `runs` gives counts by reviewer and by category. Each denominator counts attempted in-scope judgments of the relevant type, including failures. Only a finding on that question counts as a flag. A completed scan with a treatment finding and no support finding can satisfy a benign support judgment (`benign_clear`). It does not count as a wholly empty scan (`benign_empty`). Abstentions, partial results and failures never count as clears.
- `paired` compares the same passage, reviewer and question rows across methods and identifies unmatched IDs. Version 2 also lists paired and unmatched rows and breaks counts down by question within each reviewer. A reviewer's `out_of_scope` excludes their own question. An authored reference's scope never disqualifies another reading of an analyzed passage. Use the `cases` rows to join matching finding IDs to the relevant assessment and reviewer rationale. A category match or exact quote cannot establish that an explanation is fair or complete.

## Optional model batch

Use the [preview and authorized execution commands](public_reading.md) for this study. Configure `COMMONLENS_ENDPOINT`, `COMMONLENS_MODEL` and `COMMONLENS_API_KEY` privately as described in the [adapter guide](inspection.md#optional-contextual-adapter). Check model compatibility, permissions, retention and cost. Prefer a versioned model ID. Never include the key in a command line or report.

The preview prints the destination, model, corpus and text fingerprints, selected IDs, fields, settings, request count and limit. It sends nothing and writes no report. Review the complete configured plan. Only after approval for precisely those requests, keep the configuration and selection fixed and explicitly supply the full destination with `--send-to` and a new output file.

The command repeats the plan before sending. Eligible items run sequentially in manifest order up to the limit (default 5, range 1–60). Each request uses the existing adapter with one item's title and body, shared instructions, model ID and generation settings. The model receives no references, judgments, reader notes, other items or local files. No retries, tools or URL visits are enabled.

The report includes UTC starts, elapsed seconds overall and per attempt, selected and attempted IDs, skipped reasons, settings, versions and validated assessments. `completed_ids` counts only status `completed`. Check the individual results for abstention, partial and failed attempts. The adapter exposes no token usage or billing data. Null costs and usage mean unknown. Check status and limitations for refusals, timeouts, malformed responses and partial findings. The CLI checkpoints the batch at the output path as attempts start and finish, then atomically replaces the checkpoint with the full scenario report. Ctrl+C during a request leaves prior results and marks the unresolved attempt `unknown_outcome`. Confirm any charges with the provider before another run. Unsent cases remain `not_attempted` or `request_limit`. Replay the partial file with `--saved` to inspect completed results offline.

The CLI returns 1 after writing results for failed or partial model attempts, 2 for invalid arguments or configuration, and 130 for an interrupted batch. The Python `evaluate` function also returns completed sidecars in memory after Ctrl+C during an attempt. Pass a fresh `checkpoint` path to retain them on disk in case the process stops. New requests may produce different interpretations. The release tests used mocks only. Live interpretation quality remains unevaluated.
