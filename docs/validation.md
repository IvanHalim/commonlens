# Release validation · 0.4.0

Local checks ran on macOS on 31 December 2026. The clean starting checkout was `953990a19132491ebeab6e7a4b9a419211caabc8` (v0.3). Before edits, all 78 Python tests, two DOM tests, 37 notebook cells, offline scenario generation, the desktop and mobile Chrome test, JavaScript syntax checks, Ruff checks and the package build passed. No pre-existing application failure was observed. Loopback HTTP tests and headless Chrome ran with permission outside the restricted sandbox.

| Check | Local result |
|---|---|
| Python, CLI and HTTP | 100 tests passed on Python 3.12.16. Cases include the exact 5,000,000-byte request boundary, multibyte passages, accumulated findings, invalid references and settings, preservation of earlier profiles and reader work, ranking isolation and scoped reviewer comparisons. |
| Ranking parity | The five-policy comparison, exploration sweep and 30-round simulation with seed 42 matched the [v0.3 samples](../examples/results/) after accounting for the software version and line endings. The [filtered regression](../tests/test_comparison.py) covers non-default weights and a strict cap. |
| Historical and supplied inputs | The original 18 reading room runs, 13 regression examples and 54 noticeboard cases retained the same results. Running the archived v0.3 scanner on the 20 Workshop letters also produced identical assessments apart from the version stamp. The [snapshot reproduction](evaluation.md#what-was-frozen) matched all 54 + 20 saved v0.2 assessments. |
| Contextual integration | Simulated responses covered disclosure and consent, bounded single-item requests, refusal, timeouts, malformed and partial output. Interrupting the second mock request preserved the first result. Offline replay kept unresolved and unsent IDs separate. |
| Reviewer comparison | Nine fabricated judgments cover six texts and two disagreements. Tests distinguish a benign reading of one question from a wholly empty assessment. They also cover missing, uncertain, unpaired and stale readings. See [coverage](coverage.md#workshop-letters). |
| Frontend | Node 24 syntax checks and three jsdom tests passed. These include literal text rendering, consent reset, blocked saves, invalid UTF-8, cancelled additions, stale comparisons and inspection responses, and retention of local ratings. |
| Chrome via Playwright | The local server passed checks at 1440 × 1000 and 390 × 844. Created a personal collection, added Unicode and multiline text, compared feeds, disputed and annotated a finding, added an excluded passage, saved, reloaded and reopened. The comparison export and session content matched. A stale upload left the previous work intact. Existing keyboard, mobile layout, comparison, reset and import tests also passed. |
| Walkthroughs | All 41 code cells across four notebooks ran with site packages disabled. IPython also executed them in-process and saved outputs validated with nbformat. Notebook 04 contains 20 code cells. |
| Code and docs | Ruff lint and format checks, Prettier on web assets and the DOM suite, relative documentation links and Git whitespace checks passed. |
| Source ZIP | A fresh extraction passed all 100 Python tests and 41 notebook cells. The two offline scenario reports matched the checkout byte for byte. |
| Python distribution | Built the source distribution and wheel with `python -m build --no-isolation` in a temporary development environment. Installed the wheel into a fresh directory without dependencies and checked the demo, five policies, inspection, session restoration and web assets with site packages disabled. |

## Limits

The [workflow](../.github/workflows/ci.yml) retains Python 3.10–3.13, notebook checks, DOM tests, Ruff, packaging and its 15-minute Chromium job. No GitHub Actions run was started. Local testing used installed Chrome and Python 3.12. It did not cover the entire Python matrix, Ubuntu browser installation, physical mobile devices, assistive technologies or a separate Jupyter kernel.

The HTTP and batch tests used a loopback simulator or deterministic mocks. No live provider was configured or authorized. No passage was transmitted to an external model. The Workshop letters and expectations are machine-authored. The reviewer identities and judgments are fabricated for tests. Live model performance, independent interpretation quality and reader outcomes remain unmeasured. See the [research protocol](research_protocol.md).
