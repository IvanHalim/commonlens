# Reproduce the inspection comparison

From the source checkout or extracted ZIP, run the following with Python 3.10 or later.

```bash
python scripts/evaluate_scenarios.py --output outputs/scenarios.json
```

This runs offline even when provider credentials exist. It prints a summary and saves UTF-8 JSON. Omit `--output` to send JSON to stdout and the summary to stderr. Use `--split development` or `--split reserved` to restrict the new inspection cases. Both options retain the reading room runs and the original 13 inspection examples. See [measured results](coverage.md) and [notebook 04](../notebooks/04_feed_and_inspection.ipynb).

## What was frozen

The [noticeboard](../examples/inspection_cases.json) is an ordinary dataset. Its [manifest](../examples/inspection_manifest.json) holds the machine-authored references. A separate writing pass produced both files without running the scanner. No human reviewer supplied judgments. We grouped related wording and paired contrasts by family and fixed the split before tuning. The development split has 35 in-scope items and two scope checks. The reserved split has 17 items from six other families. It targets relationships beyond the literal patterns, so differences between splits also reflect differences in difficulty.

We ran the unmodified v0.2 checkout at `125e36268f090bde5ba97fdb38ba5e5101bde4c5` on all 54 items and saved [its assessments](../examples/inspection_v02.json) before scanner edits. The rule changes used development passages and results. We examined reserved items and scores for reporting after freezing the scanner. All published families are now exposed. Use new families for a future comparison. This procedure provides no independent human validation.

The evaluator checks the full dataset and manifest fingerprints, assessment IDs, analyzer versions, languages, text fingerprints and evidence. To independently reproduce the snapshot in a Git checkout with the old commit, run the following from the repository root. It reads the current examples using the old implementation in a temporary directory.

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
data = load_dataset(folder / "inspection_cases.json")
cases = json.loads((folder / "inspection_manifest.json").read_text("utf-8"))["cases"]
snapshot = json.loads((folder / "inspection_v02.json").read_text("utf-8"))
assert data.fingerprint() == snapshot["dataset_fingerprint"]
actual = {c["id"]: inspect_item(data.item(c["id"]), language=c["language"]) for c in cases}
assert actual == snapshot["assessments"]
print(len(actual), "assessments match")
PY
)
```

## Reading the report

- `feed` records each reading room comparison. `inspection` retains the original development checks. `evaluation` contains the selected noticeboard manifest, text fingerprints, versions, `baseline`, `offline` and any requested `contextual` run. `changed` identifies changes in status or findings between offline versions. There is no sampling or seed.
- Each run has validated `assessments` keyed by ID, `excluded` reasons, `counts`, `missed` positive IDs and `flagged` benign IDs. Groups under `by_category`, `by_family` and `by_split` use the same counting rules. The category is the reference question. Look up the full passage by ID in the corpus.
- Counts are pairs of numerator and denominator. A positive matches if any retained finding has the expected category. A benign or uncertain flag counts any returned finding on that reference type. Only a completed, empty assessment counts as `benign_clear`. Uncertainty in a reference and an analyzer's decision to abstain are separate observations.
- Abstentions, failures and partial results use all in-scope attempts as their denominator. Failed attempts remain in the positive and benign denominators. Partial results contribute only retained findings. The span denominator includes each retained quote once. A zero denominator means there was nothing to check. Neither a category match nor an exact quote establishes that a finding fairly describes the speaker.
- Unsupported language, requests for verification outside the text, skipped analyses and cases beyond a batch limit stay outside those denominators. When comparing a limited batch with an offline run, compare only the same IDs. Each run's aggregate describes its own attempted set.

## Importing judgments

Use this only when reviewers have actually supplied judgments. Record their source, collection method, independence, blinding and any exposure to the scanner or expectations. Use pseudonymous reviewer IDs and permissioned material. Store the review file privately. The report includes selected judgments and their rationales.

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

Each item, reviewer and category combination may occur once. Different reviewers can disagree. The evaluator keeps the selected judgments in `evaluation.reviews` with status `external_unverified`. Join each judgment to assessments by item ID to examine agreement and the cited words. The importer cannot establish independence. It leaves the unreviewed reference counts intact.

## Optional model batch

Configure `COMMONLENS_ENDPOINT`, `COMMONLENS_MODEL` and `COMMONLENS_API_KEY` in the local process as described in the [adapter guide](inspection.md#optional-contextual-adapter). Check provider terms, retention and cost. Preview the exact selection first.

```bash
python scripts/evaluate_scenarios.py --contextual --split reserved --max-requests 5
```

The preview prints the provider, model, corpus fingerprint, selected IDs, fields, settings, request count and limit. It sends nothing and writes no report. To authorize those requests, keep the configuration and selection fixed and explicitly supply the full destination. Use a new output file for each live batch.

```bash
python scripts/evaluate_scenarios.py --contextual --split reserved --max-requests 5 \
  --send-to "$COMMONLENS_ENDPOINT" --output outputs/reserved-live.json
```

The command prints the plan before sending. It processes eligible cases in manifest order up to the limit (default 5, range 1–60). Each sequential request uses the existing adapter, with the one item's title and body, shared instructions, model ID and generation settings. It sends no references, reviewer notes, other items or local files. No retries, tools or URL visits are enabled.

The report includes start time in UTC, elapsed seconds overall and per attempt, settings, versions, selected IDs, skipped IDs with reasons, and validated sidecars. Check status and limitations for refusals, timeouts, malformed responses and partially retained findings. The command returns 1 after writing results if any model attempt failed or was partial. Invalid arguments or configuration return 2. A new call can produce different results. The release tests used mocks only. Live interpretation quality remains unevaluated.
