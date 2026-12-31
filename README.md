# CommonLens

**Broader perspectives. Shared understanding.**

CommonLens helps readers explore relevant perspectives, understand how a feed was selected and examine language that may restrict judgment. You choose your interests and how much to explore. The app never infers a political identity.

**Version 0.5 runs offline with Python 3.10+ and no runtime dependencies.** The demo offers five ranking policies, a shared baseline, optional reasoning inspection, JSON/CSV imports and four executable walkthroughs. All demo posts, sources, annotations and audience ratings are fictional. An optional model connection is off by default.

**New in v0.5** · The [published reading study](docs/public_reading.md) covers 32 English excerpts from 16 GOV.UK documents. All 32 scans finished without findings. Independent readings and live contextual evaluation are pending. Reviewers should receive only their own [first-reading packet](docs/review.md) before seeing results.

## Run it

Extract the ZIP, open a terminal in the extracted `commonlens` directory, and run:

```bash
python -m commonlens serve
```

Open **http://127.0.0.1:8765** in a current browser. Use `python3` instead of `python` if that is your system's command. On Windows, `py -3 -m commonlens serve` also works when Python is installed through the standard launcher. Stop the server with Ctrl+C.

If port 8765 is occupied:

```bash
python -m commonlens serve --port 8766
```

The server binds only to your own computer. It is a local development application, not a public hosting server. Core features work offline after extracting the project. Optional notebook, packaging and browser-test tools require separate installation.

## Read your own collection

1. On **Explore feeds**, choose **New collection** to start empty. For a bulk import, use **Import JSON or CSV** in feed settings. You can try the [Workshop letters](examples/reading_cases.json), a small fictional collection.
2. Choose **Add passage**. Paste a title and text, supply the source name, publication date and topic, then confirm the first topic as a starting interest. You can include a source link and note what you omitted. Leave ratings and perspective judgments unknown.
3. For a new topic, keep the current profile and filters or explicitly select equal interest in all topics. If the passage falls outside the feed, check the topic filters, relevance floor and feed length.
4. Open **Inspect reasoning** and choose **Check explicit patterns**. Dispute a finding or add a note. A configured model offers a separate, optional interpretation.
5. Choose **Save session** and check your downloads for `commonlens-session.json`. Use **Open session** to continue after closing the tab. The app validates the complete file and recalculates the feeds.

**Keep session files private.** They contain all passages, settings, assessments and notes. Work stays in memory until you request an export. Usefulness ratings stay in this browser, associated with the original dataset fingerprint. [Session limits and format](docs/data_contract.md#reading-session-v1) explain what is restored.

## Try the feed

1. Choose a profile, topics and query. Open **Why this feed?** to see which posts qualified and which perspectives, sources and repeated texts the feed contains. A shortage of relevant alternatives can limit what any policy shows.
2. Adjust **Room for discovery** or **Hostility penalty**. Compare the second feed with default CommonLens to see which posts entered, moved or left. **Restore default ranking** keeps the same interests, filters, relevance floor and feed length. **Reset settings** starts over.
3. Open **Why this post?** to inspect the terms the ranker actually used. Supplied evidence and hostility annotations can be incorrect or missing. The hostility penalty uses only that input. Anger and criticism of a policy have no separate penalty.
4. Open **Inspect reasoning** on a post to read its full text, choose **Check explicit patterns** for English text or import an assessment. You can disagree, add a note, export or clear the result. No inspection, review or note can affect selection.
5. Under **Experiments**, compare the five policies, sweep exploration weights or export local usefulness ratings. Ratings stay in browser storage until cleared and never train a model.

For a small worked example, import [the reading room](examples/reading_room.json) and choose **4 posts** under **Fine-tune the experiment**. A proposed evening trial has little approval from either fictional panel. Raise the approval weight to 100% and see whether the proposal stays visible. [The measured scenarios](docs/coverage.md) also show how repetition, missing labels and a strict source cap affect coverage.

## Inspect one passage

```bash
python -m commonlens inspect energy-01 --output outputs/energy.json
python -m commonlens inspect roll --data examples/reasoning.json
python -m commonlens inspect roll --data examples/reasoning.json --import-assessment examples/roll.assessment.json
```

Choose a new output file for each scan. The first example highlights a headline that casts questions as a sign of corruption. The offline scan misses an indirect condition across two paragraphs in `roll`. Importing the separate authored example shows one tentative reading and the supporting words. A finding concerns the supplied wording. It cannot establish truth, intent or effects on a reader.

The [rubric, JSON format and provider guide](docs/inspection.md) describe all three questions, review commands and limits. If you configure a compatible Chat Completions endpoint, the dialog or `inspect ITEM --contextual` previews the destination and fields. Only explicit opt-in sends the item's title and body, rubric, model ID and generation settings to that provider. Live model quality is unevaluated.

Uploads and the latest inspection per item stay in the current session. The local server never writes uploaded datasets or results to disk. Save the session or export individual assessments before replacing them, changing datasets or reloading. Keep exports private if their passages, queries or notes are sensitive. Source links open external websites only when you follow them.

## Ranking methods

| Policy | Goal | Important distinction |
|---|---|---|
| Chronological | Order by publication timestamp | A baseline, not an automatic quality filter |
| Engagement proxy | Order by supplied engagement score | The bundled scores are fictional; this is not a replica of a commercial feed |
| Relevance only | Match declared interests and query text | Relevance is a transparent proxy, not observed satisfaction |
| Text diversity (MMR) | Balance relevance and lexical novelty | Different wording does not necessarily mean a different viewpoint |
| CommonLens | Balance relevance, multiple diversity signals, evidence and cross-audience approval, with a hostility penalty | All annotations are supplied inputs; quality judgments remain inspectable |

CommonLens uses deterministic greedy selection, with item ID as the tie-breaker. It does not guarantee globally optimal selection or that every metric improves. In the default fictional example, text-diversity ranking represents more sources than CommonLens; inspect the trade-offs rather than expecting a universal winner.

## Reproduce an experiment

```bash
python -m commonlens validate
python -m commonlens compare --profile curious --k 12 --output outputs/comparison.json
python -m commonlens compare --data examples/reading_room.json --k 4 --exploration 0.9 --hostility-penalty 0.25 --output outputs/room.json
python -m commonlens compare --topic housing --query "tenant access" --output outputs/housing.json
python -m commonlens sweep --profile curious --output outputs/sweep.csv
python -m commonlens simulate --rounds 30 --seed 42 --output outputs/simulation.json
python scripts/evaluate_scenarios.py --output outputs/noticeboard-v05.json
```

Comparison JSON includes the requested runs and a default CommonLens baseline on the **same eligible pool**. Each run includes metrics, selected posts, score terms, text fingerprints and `changes` relative to that baseline. A null rank means the post was absent from that selection. A score term alone cannot tell you how changing its weight would change the order.

Keep the normalized dataset with your results. The dataset fingerprint identifies the input but cannot reconstruct it. The [v0.3 comparison](examples/results/comparison.json), sweep and simulation use the demo defaults. Under the same runtime, v0.5 reproduces those rankings and measurements with its own version stamp. The scenario script reproduces [the fixture measurements](docs/coverage.md) and includes the separate inspection provenance. Ranking is deterministic. Model responses can vary.

The simulation models reinforcement of topic interests under an explicitly specified click rule. It does not model political beliefs or predict what real people will do. Vary assumptions and seeds before interpreting a simulated difference.

### Replay the published passages offline

```bash
python scripts/verify_public.py
python scripts/evaluate_scenarios.py --corpus examples/public_reading.json \
  --manifest examples/public_manifest.json --max-requests 32 \
  --saved examples/results/public_offline.json --saved-run offline --output outputs/public-replay.json
```

This verifies the frozen inputs and compares a fresh local scan with the [saved assessments](examples/results/public_offline.json). The request cap sizes a preview only. No human answers were inferred from empty scans. See the [study handoff](docs/public_reading.md#reproduce-and-continue) for optional re-acquisition, blinded review, provider approval and replay.

### Compare synthetic inspection results

The scenario command above reproduces the historical 54-passage noticeboard comparison and earlier regression cases. To use supplied material and replay saved assessments offline, try this example with a new output path.

```bash
python scripts/evaluate_scenarios.py \
  --corpus examples/reading_cases.json --manifest examples/reading_manifest.json \
  --saved examples/reading_v02.json --reviews examples/reading_reviews.json \
  --output outputs/reading-v05.json
```

The 20 Workshop letters and their references are machine-authored. The nine reviewer judgments are **fabricated test cases**. The unchanged v0.3 scanner found 6/6 explicit concerns but abstained on 5/6 benign counterparts. It missed all four broader contextual concerns. [Coverage](docs/coverage.md#workshop-letters) explains the difference.

For your own collection, pair the exported dataset with an [evaluation manifest](docs/evaluation.md#unlabelled-manifests). You can omit both `--saved` and `--reviews`. To replay assessments without spending more model requests, point `--saved` at a session, report or checkpoint. The [evaluation guide](docs/evaluation.md) explains the comparison rules and independent review requirements.

With a [provider configured](docs/inspection.md#optional-contextual-adapter), preview an eight-item batch without transmitting passages.

```bash
python scripts/evaluate_scenarios.py \
  --corpus examples/reading_cases.json --manifest examples/reading_manifest.json \
  --group contextual --contextual --max-requests 8
```

After reviewing the destination and selection, add `--send-to "$COMMONLENS_ENDPOINT" --output outputs/letters-live.json` only to authorize that batch. Use a fresh path for each run. No live results or independent reviewer judgments are bundled.

## Use your own data

```bash
python -m commonlens export-demo --output outputs/template.json
python -m commonlens validate examples/import_example.csv
python -m commonlens serve --data examples/import_example.csv
```

Or use **Import JSON or CSV** in the sidebar. On narrow screens, expand **Adjust feed settings** first.

Browser dataset imports accept up to 1.5 MB. Ordinary API requests and CLI datasets have a 2 MB limit. A collection holds up to 1,000 posts. Individual assessment imports accept up to 500 KB and sessions up to 5 MB, including a normalized collection of at most 1.5 MB.

Required CSV columns:

```text
id,title,body,source,topic,viewpoint,published_at
```

Optional fields include `source_family`, `quality`, `hostility`, `engagement`, `annotation_note`, `url` and JSON-encoded `ratings`. Blank annotation values remain unknown. JSON supports explicit profiles and audience panels. See [the data contract](docs/data_contract.md) for the schema and examples.

## Python API

```python
from commonlens.data import load_demo
from commonlens.experiment import compare
from commonlens.models import Options

result = compare(
    load_demo(),
    profile_id="builder",
    k=12,
    options=Options(exploration=0.45, source_cap=2),
    topics=["ai_work", "digital_privacy"],
)

print(result["runs"]["commonlens"]["metrics"])
```

Running from the project directory needs no installation. For an installed CLI and imports from another directory, optionally use a virtual environment:

```bash
python -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows PowerShell instead: .venv\Scripts\Activate.ps1
python -m pip install -e .
commonlens serve
```

Installing the package may download build tooling; the direct `python -m commonlens` route does not.

## Jupyter walkthroughs

| Notebook | What it teaches |
|---|---|
| [01 — Data and relevance](notebooks/01_data_and_relevance.ipynb) | Provenance, topic-specific perspectives, TF-IDF, explicit interests, missing labels and imports |
| [02 — Rankers and trade-offs](notebooks/02_rankers_and_tradeoffs.ipynb) | MMR, marginal score explanations, panel approval, exposure metrics, parameter sweeps and ablations |
| [03 — Feedback loops and research design](notebooks/03_feedback_loops_and_research_design.ipynb) | Toy feedback dynamics, sensitivity to assumptions and seeds, invariants and the boundary between simulations and human evidence |
| [04 — Feed and inspection](notebooks/04_feed_and_inspection.ipynb) | Feed sensitivity, exact spans, saved sessions, synthetic comparisons and offline replay of published passages |

To run them interactively in the virtual environment:

```bash
python -m pip install -e ".[notebooks]"
python -m jupyterlab
```

Open the notebooks in order. Saved outputs accompany the release; cells can be rerun. The core experiments do not download data or models. The notebooks include original SVG charts and interpretation exercises.

To regenerate saved outputs without a running Jupyter server, use `python scripts/execute_notebooks.py` in the notebook-enabled environment. It executes the trusted project cells through IPython in-process and records that execution method in notebook metadata.

## Validation

```bash
python -m unittest discover -s tests -v
python scripts/check_notebooks.py
```

The first command covers input validation, ranking properties, deterministic output, missing data, metric calculations, simulation invariants, CLI behavior and loopback HTTP integration. The second executes every notebook code cell without requiring Jupyter; it is a smoke check, not a renderer.

Optional DOM integration checks use Node.js 18+ and jsdom, with the real Python ranker behind a test fetch adapter:

```bash
npm ci --ignore-scripts
npm test
```

Set `COMMONLENS_PYTHON` to your Python executable if it is not named `python`. These checks exercise rendering logic and controls; they do not verify browser layout.

Optional browser integration tests exercise the actual interface:

```bash
python -m pip install -e ".[browser]"
python -m playwright install chromium
python scripts/smoke_browser.py
```

Optional formatting and packaging:

```bash
python -m pip install -e ".[dev]"
ruff check commonlens tests scripts
ruff format --check commonlens tests scripts
python -m build
```

GitHub Actions is configured for Python 3.10–3.13, notebook smoke checks, DOM tests, Ruff, a package build and a separate 15-minute Chromium job against the local server. See [validation notes](docs/validation.md) for actual local results and limits.

## How to read the results

Source diversity, perspective diversity, relevance and hostility are different dimensions. A broad feed can still be unhelpful. A calm post can be misleading; a forceful objection can be justified. No policy enforces a 50/50 ideological split or treats the middle position as correct.

Perspective labels belong to a post on a topic, not to a person's inferred identity. In the demo, every viewpoint includes constructive and hostile examples. Missing annotations add zero to their score terms and are reported in coverage metrics; missing hostility is not evidence of harmlessness.

The cross-audience proxy uses supplied group means and counts. It does not infer audience groups, model annotation uncertainty, or reproduce Community Notes. Favoring broad approval can also disadvantage valid minority arguments; investigate that failure mode.

For a real-world evaluation, use independently annotated data and independent outcome measures. Offline exposure differences and toy simulations cannot establish that the algorithm reduces polarization. See [methodology](docs/methodology.md), the [data card](docs/data_card.md) and [research protocol](docs/research_protocol.md).

## Project map

| Path | Responsibility |
|---|---|
| `commonlens/models.py`, `data.py` | Validation and JSON/CSV import |
| `commonlens/text.py` | Auditable TF-IDF and cosine similarity |
| `commonlens/ranking.py` | Five policies and score explanations |
| `commonlens/metrics.py`, `experiment.py` | Exposure measurements, comparisons and sweeps |
| `commonlens/inspection.py`, `provider.py` | Validated assessments, offline scan and optional contextual request |
| `commonlens/session.py` | Single-passage additions, validation and session reconstruction |
| `commonlens/simulation.py` | Explicitly hypothetical topic-feedback model |
| `commonlens/server.py`, `web/` | Local HTTP API and responsive browser interface |
| `commonlens/cli.py` | Command-line experiments |
| `notebooks/` | Executable learning walkthroughs |
| `tests/` | Behavioral and integration checks |
| `scripts/` | Scenario evaluation, corpus and notebook builders, browser and notebook checks |

## Future work

Collect independent relevance and interpretation judgments on held-out examples. Test whether readers understand unfamiliar arguments and can identify unsupported inferences without dismissing legitimate disagreement. The [research protocol](docs/research_protocol.md) separates those questions from longer-term claims about polarization or harmful radicalization.

Contributions should include falsifiable questions and reproducible comparisons. See [CONTRIBUTING.md](CONTRIBUTING.md).

Code and original documentation use the MIT license. See [data licensing](docs/data_card.md#licensing) for the CC0 dedication of original synthetic fixtures. Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). See the [GOV.UK credits](examples/public_manifest.json). Other imported material retains its own rights.

