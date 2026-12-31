# Release validation · 0.3.0

Local checks ran on macOS on 31 December 2026. The starting checkout was `125e36268f090bde5ba97fdb38ba5e5101bde4c5`. Before edits, 66 Python tests, two DOM tests, the desktop and mobile Chrome smoke test, 33 notebook cells, scenario generation, lint, formatting, JavaScript syntax and the package build passed. No pre-existing application failure was observed. Loopback tests and headless Chrome needed permission to run outside the restricted sandbox.

| Check | Local result |
|---|---|
| Python behavior, CLI and HTTP | 78 tests passed on Python 3.12.16. Includes ranking isolation, imports, prior assessment preservation, exact Unicode offsets, language skips, family grouping, separate review judgments and adapter failures. |
| Ranking parity | Regenerated the [sample exports](../examples/results/). The five-policy comparison, exploration sweep and 30-round simulation with seed 42 matched v0.2 after accounting for the version string and line endings. The [filtered regression](../tests/test_comparison.py) also checks non-default weights and a strict cap. |
| Inspection and feed scenarios | Repeated offline evaluations produced identical JSON. The [reproduction command](evaluation.md#what-was-frozen) matched all 54 saved v0.2 assessments using the original commit. The [coverage table](coverage.md) reports results by split and question, trade-offs and misses. |
| Frontend | Node 24 syntax checks and two jsdom tests passed. These use the Python engine and check untrusted text, stale data, consent, cancellation and preservation of notes. |
| Chrome via Playwright | Headless Chrome passed against the local server at 1440 × 1000 and 390 × 844. Covered keyboard focus and Escape, overflow, comparison and reset, ratings, imports and visible errors, Unicode highlights, disputes, cancelled replacement, export and re-import, stale evidence and unsupported language. |
| Walkthroughs | All 37 code cells across four notebooks ran with site packages disabled. IPython also executed them in-process and saved outputs validated with nbformat. Notebook 04 contains 16 code cells. |
| Code and docs | Ruff lint and format checks, Prettier on the JavaScript and DOM tests, relative documentation links and Git whitespace checks passed. |
| Source ZIP | A fresh extraction passed all 78 Python tests and 37 notebook cells, demo and CSV validation, and the authored multi-paragraph assessment import. The offline scenario JSON matched the checkout byte for byte. |
| Python distribution | Built the source distribution and wheel with `python -m build --no-isolation` in a temporary development environment. Installed the wheel into a fresh directory without dependencies. Verified the demo, all five policies, inspection and web assets with site packages disabled. |

## Limits

The [workflow](../.github/workflows/ci.yml) adds a 15-minute Chromium job alongside the existing Python matrix, notebooks, DOM tests, Ruff and build. No remote GitHub Actions run was started. The local test used installed Chrome and Python 3.12. The full Python matrix, Ubuntu browser installation, physical mobile devices, assistive technologies and a separate Jupyter kernel were outside that run.

The HTTP and batch tests used a loopback simulator or deterministic mocks. No live provider was configured or authorized for evaluation. No item was sent to an external provider. Live interpretation quality is unknown. The new texts and judgments are machine-authored and unreviewed. No independent human judgments or reader outcomes were measured. The [research protocol](research_protocol.md) describes separate follow-up questions.
