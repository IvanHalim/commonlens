# Release validation · 0.5.0

## Baseline and plan

Local checks ran on macOS on 31 December 2026. The clean checkout started at v0.4 commit `62f9c3d3b2c56b91254ee28dd774a65679c81991`. Before edits, 100 Python tests, three DOM tests, 41 notebook cells, both scenario reports, desktop and mobile Chrome checks, JavaScript syntax checks, Ruff and a package build passed. No pre-existing failure was observed.

The plan was to preserve the product and inspection code, record selection and freeze the real texts, extend the existing comparison and import scripts, then verify offline replay, private review and distribution. The ranking, eligibility, session, inspection and provider implementations are unchanged. Version 0.5 extends the evaluation files. See [sampling](sampling.md) for the pre-analysis rule and [public reading](public_reading.md) for the run ID and observed results.

## Local checks

| Area | Result |
| --- | --- |
| Python, CLI and HTTP | 116 tests passed on Python 3.12.16 with site packages disabled. Includes ranking isolation, session validation, new [unlabelled inputs](../tests/test_unlabelled.py), [packet tests](../tests/test_packets.py), [release boundaries](../tests/test_release.py) and [offline sample verification](../tests/test_public_sample.py). |
| Ranking parity | Reproduced the five-policy comparison, exploration sweep and 30-round simulation with seed 42 from the v0.3 sample files, allowing for version and line endings. The [filtered regression](../tests/test_comparison.py) also exercises non-default weights and a strict cap. |
| Synthetic regression | Both v0.4 scenario reports matched after accounting for the version stamp, including the 18 feed scenarios, 13 regression examples, 54 noticeboard items, 20 Workshop letters and their nine fabricated judgments. |
| Published material | Matched all 32 title/body pairs and their metadata against the original 16 Content API records. The optional acquisition command fetched those 16 records independently and matched again. The v0.4 checkout and v0.5 scanner gave identical assessments apart from the version. Replayed the [saved report](../examples/results/public_offline.json) offline. |
| Human workflow | Generated two HTML and CSV pairs. Verified all 32 exact texts and 96 blank rows per packet, then regenerated identical files using the [handoff](public_reading.md). Synthetic returns exercised both stages, including missing answers, conflicting judgments, outside context, partial coverage, stale text, changed explanations and evidence. |
| Contextual integration | Previewed 32 eligible requests with cap 32 and no configured model or destination. No live requests. Synthetic responses exercised consent, payload contents, denied transfers, abstention, failure, partial findings and interruption. Offline replay retained unresolved and skipped IDs, including on repeated replay. |
| Frontend | Node 24 syntax checks and three jsdom tests passed. Verified feed rendering, controls, feedback, consent reset, stale replies and session restoration. |
| Chrome via Playwright | Passed at 1440 × 1000 and 390 × 844 on the local server. Included keyboard use, mobile layout, comparison, rejected uploads, notes, disputes, personal collection and session restoration. |
| Walkthroughs | All 43 code cells across four notebooks passed without site packages. IPython ran them in-process and nbformat validated saved outputs. Notebook 04 includes 22 code cells. |
| Code and documentation | Ruff lint and format, Prettier for web assets and DOM tests, relative documentation links and Git whitespace checks passed. |
| Source ZIP | A fresh extraction passed the Python tests, notebook checks, Chrome smoke test, sample verification and offline replay. Both synthetic reports matched those from the checkout. |
| Python packaging | Built the source distribution and wheel with `python -m build --no-isolation`. Installed the wheel into a fresh directory without dependencies and checked the demo, five policies, inspection, session restoration and web assets. |
| Release contents | Checked the public ZIP and source distribution against the [public file list](../MANIFEST.in). An isolated packaging test with dummy private files confirmed that packets, responses, credentials and checkpoints stayed out. The wheel contains the app, demo, licences and package metadata. |

## Limits

The [CI workflow](../.github/workflows/ci.yml) retains Python 3.10–3.13, notebook checks, DOM tests, Ruff, packaging and a separate Chromium job. No remote CI run was started. Local testing used installed Chrome and Python 3.12. Loopback and Chrome tests ran outside the restricted sandbox. Coverage does not include the full Python matrix, Ubuntu browser installation, physical mobile devices, assistive technologies or a separate Jupyter kernel.

Only public source retrieval used the external network for this study. Inference tests used local or simulated responses. No provider compatibility or quality measurement was possible. No participants were contacted and no responses were collected. Tests cannot establish independence, fairness of interpretations or any effect on readers. See the [research protocol](research_protocol.md).
