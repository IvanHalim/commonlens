# What did the scanner return on published writing?

**All 32 scans completed without a finding.** There were no abstentions, partial results or failures. That establishes how often this narrow scanner spoke up here. It leaves open whether any concern was missed. The [first reading](review.md) is the next step. Keep this report, the repository and notebook away from prospective reviewers until their first answers are frozen.

## What was measured

[32 distinct English texts](../examples/public_reading.json) come from 16 original documents, two excerpts each. There are 13 first-listed publishing organisations on **one UK government platform**. News stories, press releases, speeches and guidance contribute eight passages each. First publication ranges from 7 November 2024 to 24 January 2025. Retrieval was 31 December 2026 UTC. Bodies contain 40–156 whitespace-delimited words. Each full inspection input was 321–999 Unicode code points, below the 12,202 limit. No input was truncated.

The [sampling record](sampling.md) describes title and paragraph selection, rights checks and the four exclusions from 20 shortlisted documents. One was too old, one involved personal information and two overlapped retained coverage. No selected passage was withheld from local storage, release or the proposed transfer on source-rights grounds. A separate decision about provider terms and approval is still required. The largest pairwise Jaccard similarity of body word five-grams was 0.0114 (`fuel-b` and `filing-b`, Unicode word tokens after case folding). This check cannot rule out shared sources or paraphrases.

[Provenance and permissions](../examples/public_manifest.json) were frozen with the inputs before scanning. The hash pins in [verify_public.py](../scripts/verify_public.py) and the [original report](../examples/results/public_offline.json) identify the exact versions. No pilot or challenge set was used. Keep the whole sample exposed for any future tuning decision.

| Measure | Observed |
| --- | --- |
| Offline, original run | `bdcdc759-5dfb-4f30-ac51-f7b77f85f713`, 2026-12-31 16:42:15 UTC, 0.005895 s on this machine |
| Completed / attempted | 32/32, including 32/32 completed empty |
| Passage with any finding | 0/32 for support, 0/32 for choice, 0/32 for treatment |
| Abstained, failed, partial | 0/32 each. No skipped IDs |
| Findings and exact spans | 0 findings, no spans to check |
| First pass | 0 respondents, 0/32 passages, 0/32 distinct texts, 0/16 documents, 0/192 planned question rows |
| Live contextual run | Pending. 0 requests sent. No paired observations or provider failures to report |
| Interpretation quality | No offline explanations to review. No live findings yet. No human finding judgments |

The v0.5.0 evaluator ran on Python 3.12.16. `code_commit` identifies the frozen inspection implementation at `62f9c3d3b2c56b91254ee28dd774a65679c81991`. Analyzer 2, rubric 1 and prompt 1 are unchanged. The prompt was never sent. Fresh timings and run identifiers vary. The v0.4 checkout produced identical assessments apart from the package version. [Synthetic regressions](coverage.md#inspection-coverage) have different denominators and authored expectations.

## Cases worth checking

Look up each ID in the dataset and in `evaluation.offline.assessments`. All three below have status `completed` and an empty findings array.

- [filing-b](https://www.gov.uk/government/news/54-million-yet-to-file-their-tax-return) combines a public-service appeal with a deadline and a possible penalty. A reviewer can ask whether the passage limits inquiry or describes a condition of filing.
- [nhs-b](https://www.gov.uk/government/speeches/prime-ministers-remarks-on-the-nhs-6-january-2025) rebuts a view of what can change and compares clinical services to everyday transactions. The target of criticism and the evidence for the analogy are distinct questions.
- [culture-b](https://www.gov.uk/government/speeches/culture-secretary-speech-at-the-creative-industries-growth-summit) reports creators' concerns about livelihoods and offers assurances. Whose position is being described matters when judging the support for a claim.

These are questions for later comparison. No review establishes a miss, unfair interpretation, attribution error or useful finding yet. No abstention occurred to assess. Category matches, benign flags, disagreement rates and support for explanations are unavailable. A valid quote can still support an unfair explanation. Sparse concerns, related passages, shared institutional language, rights-driven exclusions and possible model exposure limit generalization. This design cannot measure reader learning, polarization, radicalization, echo chambers or long-term resistance to manipulation.

## Reproduce and continue

Use Python 3.10+ from the source root. These shell commands use a fresh private working directory. Keep its path when resuming later. The [review guide](review.md) gives the same stages with fixed example paths and explains the CSV columns.

### 1. Check the freeze and run offline

```sh
mkdir -p outputs
work=$(mktemp -d outputs/public-XXXXXX)
echo "$work"
corpus=examples/public_reading.json
manifest=examples/public_manifest.json
public_compare() {
  python scripts/evaluate_scenarios.py --corpus "$corpus" --manifest "$manifest" --max-requests 32 "$@"
}
python scripts/verify_public.py
public_compare --output "$work/offline.json"
public_compare --saved examples/results/public_offline.json --saved-run offline --output "$work/replay.json"
```

Optional source audit only, with network access and curl. It reads just the 16 selected Content API records. Keep full responses outside the project. If a page has changed, investigate the difference and preserve the original frozen sample.

```sh
cache=$(mktemp -d)
python scripts/verify_public.py --acquire "$cache/sources"
python scripts/verify_public.py --sources "$cache/sources"
```

### 2. Collect the first readings privately

```sh
python scripts/review_packets.py first --corpus "$corpus" --reviewers R01 R02 --out-dir "$work/first"
mkdir "$work/returned-first" "$work/returned-second"
```

Give each willing reader only their own HTML and blank CSV. Collect responses independently. Leave skipped answers blank. Keep the original returns in `$work/returned-first`. Only after closing the first round, list the files actually returned and freeze them. No returns means this step stays pending. Provider preview does not require a freeze.

```sh
python scripts/review_packets.py freeze --corpus "$corpus" \
  --responses "$work/returned-first/R01.csv" "$work/returned-first/R02.csv" --output "$work/frozen.json"
public_compare --reviews "$work/frozen.json" --saved examples/results/public_offline.json \
  --saved-run offline --output "$work/first-comparison.json"
```

### 3. Preview without sending

```sh
public_compare --contextual
```

The archived `evaluation.contextual_plan` lists all 32 IDs and fingerprints in order, 32 proposed requests, hard cap 32 and zero exclusions. Destination, model and estimated cost are unknown. The local preview confirmed that configuration was missing. Configure `COMMONLENS_ENDPOINT`, `COMMONLENS_MODEL` and `COMMONLENS_API_KEY` privately per the [adapter guide](inspection.md#optional-contextual-adapter), then repeat the preview. Do not put secrets in commands, reports or notebooks.

Check the actual destination, preferably versioned model, supported Chat Completions JSON-object response mode and `max_tokens=1600`, selected IDs, permissions, retention, attribution and potential cost with the owner. No compatibility test with a live model has occurred. Only one title/body at a time, shared instructions, model ID and generation settings may leave. No other items, sidecars, reviewer data or provenance accompany them.

### 4. Only with explicit authorization for that exact plan

Keep the previewed settings fixed. This command transmits data and may incur charges. Credentials alone give no approval.

```sh
public_compare --contextual --send-to "$COMMONLENS_ENDPOINT" --output "$work/live.json"
```

Preserve the original report or interrupted checkpoint. Do not retry to select a preferred result. A repeat requires separate approval and a new path. The [evaluation guide](evaluation.md#optional-model-batch) explains exit codes and unknown outcomes. A seed cannot ensure regeneration.

### 5. Recompute locally and review actual explanations

```sh
public_compare --saved "$work/live.json" --saved-run contextual --output "$work/live-replay.json"
```

If first answers exist, compare them against both methods. Inspect `review_comparison.paired` by reviewer, question and item, along with unmatched rows. Keep failures, uncertain readings and disagreement visible. The paired operational summary alone says nothing about human judgments.

```sh
public_compare --reviews "$work/frozen.json" --saved "$work/live.json" \
  --saved-run contextual --output "$work/paired.json"
```

Use the **original scenario report** containing both methods for finding review. Use the bundled offline report if no live report exists. A raw interruption checkpoint can be replayed for counts but is not a complete two-method report. The first command counts unreviewed findings without requiring responses.

```sh
report=examples/results/public_offline.json
# For a full original live report instead, set report="$work/live.json"
python scripts/review_packets.py quality --corpus "$corpus" --report "$report" --output "$work/pending.json"
```

With actual findings and a frozen first round, generate shuffled, method-hidden packets and distribute each privately. Do not run the final command until genuine second responses have arrived. List only the respondents. Keep the seed and report unchanged.

```sh
python scripts/review_packets.py second --corpus "$corpus" --report "$report" \
  --frozen "$work/frozen.json" --seed 42 --out-dir "$work/second"
python scripts/review_packets.py quality --corpus "$corpus" --report "$report" \
  --frozen "$work/frozen.json" --seed 42 --responses "$work/returned-second/R01.csv" \
  "$work/returned-second/R02.csv" --output "$work/quality.json"
```

Read supported, partly supported, unsupported and uncertain counts beside the individual rationales, earlier concerns addressed and unreviewed findings. Count distinct texts, documents and reviewers separately. A zero denominator means unavailable. Never publish names, private returns, packets or checkpoints as part of the release.

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). See [source-by-source attribution](../examples/public_manifest.json).
