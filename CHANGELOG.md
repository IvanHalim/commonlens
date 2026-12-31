# Changelog

## 0.5.0 — 2026-12-31

- Added 32 licensed English passages from 16 GOV.UK documents, a [sampling record](docs/sampling.md), a source verifier and the [original offline run](examples/results/public_offline.json). All 32 scans completed without findings. Human readings and live model evaluation are pending.
- Added an unlabelled v2 manifest and operational counts. Kept v1 authored references and synthetic results separate. The five policies, session behaviour, offline rules, rubric and provider prompt remain unchanged.
- Added [two private review stages](docs/review.md) with blank CSV templates, frozen returns, individual disagreements and shuffled review of exact findings. Replay compares matching passage, reviewer and question rows.
- Extended the existing provider preview and checkpoint path with per-item transfer permissions, run identifiers and timing. No credentials are needed for offline reproduction.
- Extended notebook 04 and the test suite. Restricted release data to named public files.

## 0.4.0 — 2026-12-31

- Added **New collection**, **Add passage**, **Save session** and **Open session** to Explore feeds. Sessions preserve settings, assessments and reader notes. The app validates them before replacement and recalculates rankings locally.
- Renamed the offline action **Check explicit patterns** and labeled model interpretation separately. The five ranking policies, analyzer v2, rubric v1 and prompt v1 are unchanged.
- Extended scenario evaluation to supplied corpora and manifests, replayable assessments and opt-in batches with interruption checkpoints. Use a fresh output path for each report.
- Added per-question and per-reviewer counts, paired comparisons, missing coverage and disagreement details. Fabricated test judgments stay separate from synthetic references.
- Added the [Workshop letters](docs/coverage.md#workshop-letters), extended notebook 04 and expanded Python, DOM and browser tests. Live model quality and independent interpretation quality remain unevaluated.

## 0.3.0 — 2026-12-31

- Added 54 synthetic inspection cases, a family split, unreviewed reference judgments, a frozen v0.2 comparison and an optional import for separate reviewer judgments.
- Updated the four English patterns to handle contractions and question boundaries. The scanner can retain tentative findings across an unrelated paragraph and abstain when later wording attributes a claim to someone else. Both versions missed all six reserved positives. See [coverage](docs/coverage.md).
- Added an optional, capped model batch using the existing adapter and explicit destination consent. Offline evaluation and CI require no credentials. Live quality remains unevaluated.
- Protected saved assessments and reader notes from silent replacement. Preserved ranking, feedback, assessment schema and import behavior.
- Expanded the reading room comparisons and notebook 04 with approval weights, concentrated missing labels and before/after inspection examples. Added a separate Chromium smoke job to GitHub Actions.

## 0.2.0 — 2026-12-31

- Added **Why this feed?** with available and selected labels, source concentration, normalized duplicates, optional source families, missing data and unfilled slots.
- Added a default CommonLens comparison with fixed eligibility, changed positions and a reset that preserves filters. Made all ranking options available from the CLI. Preserved the five ranking policies, exact-source caps and legacy feedback fingerprints.
- Added one item inspector and `inspect` command with an offline English scan, validated assessment files, Unicode evidence spans, reader notes and disputes. Inspection never affects ranking.
- Added an optional, explicitly enabled Chat Completions request. Offline use still requires only Python.
- Added synthetic contrasts, an executable evaluation script and notebook 04. Extended browser, CLI, HTTP, validation and regression checks.

## 0.1.0 — 2026-12-30

- Local browser application with responsive feed comparison, experiment dashboard and method explanations.
- Five deterministic ranking policies with transparent score contributions.
- Declared-interest profiles, topic filters, query matching and configurable ranking weights.
- JSON/CSV import, validation and reproducible result exports.
- Exposure metrics with annotation coverage and explicit unknown values.
- Parameter sweeps and a seeded, hypothetical topic-feedback simulation.
- Original fictional demo corpus and three executable Jupyter walkthroughs.
- Behavioral tests, HTTP/CLI integration checks, optional browser checks and GitHub Actions configuration.
- No runtime dependencies or API keys required for the core application.

