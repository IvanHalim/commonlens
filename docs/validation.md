# Release validation · 0.1.0

Validation performed on 2026-12-30 using Python 3.12 on Linux.

| Check | Result |
|---|---|
| Python behavioral, CLI and live HTTP integration suite | 37 tests passed |
| JavaScript syntax | `node --check commonlens/web/app.js` passed |
| DOM integration with the real Python ranker | 2 tests passed: feed/controls/feedback/sweep/export and literal rendering of untrusted text |
| Notebook code-cell smoke check | All 21 code cells across three notebooks passed |
| Notebook execution with saved rich outputs | All three executed through in-process IPython; notebook schema validated |
| Python lint and format | Ruff checks passed |
| Fresh source-ZIP extraction | 37 tests, all notebook code cells and demo validation passed with Python site packages disabled |
| Distribution build | Wheel and source distribution built successfully |
| Built-wheel runtime smoke check | Demo data, five rankers and all browser assets loaded without third-party site packages |
| Documentation links | All relative Markdown file links resolve |

The release archive passed a fresh-extraction check and dependency-free core test run. Core runtime imports do not require third-party Python packages.

## Limits of this verification

The graphical browser smoke test could not run in this execution environment: no working local Chromium binary was available, the browser download was unavailable, and the separate cloud browser could not reach the workspace's loopback server. DOM and HTTP checks passed, but they do not verify desktop/mobile visual rendering. `scripts/smoke_browser.py` is included for a real-browser check on a machine with Chromium installed.

A separate Jupyter kernel could not start because the environment did not permit its socket transport. Notebook code was executed both directly and through IPython in-process, with saved outputs and explicit execution metadata. A full interactive Jupyter session was not verified here.

The GitHub Actions configuration targets Python 3.10–3.13. A remote GitHub Actions run has not been performed as part of this ZIP delivery. No repository was published.

