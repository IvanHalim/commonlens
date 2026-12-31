# Release validation · 0.2.0

Local checks ran on macOS on 31 December 2026. At the initial checkout (`04cd4e5`), 37 Python tests, two DOM tests and all 21 notebook code cells passed. The sandbox initially blocked HTTP tests from opening a loopback port. They passed with loopback access. No baseline code failures were observed.

| Check | Result |
|---|---|
| Python behavior, CLI and HTTP | 66 tests passed on Python 3.12.16. Includes a loopback mock provider, malformed responses, explicit consent, stale text, multiline CSV, inspection isolation and baseline comparisons. |
| v0.1 parity | The default demo matched the previous sample export on all five orders, scores, components, explanations and legacy metric values. Seed 42 produced identical 30-round simulation traces. A [filtered regression](../tests/test_comparison.py) freezes all five orders with a strict cap and non-default weights. |
| Frontend | Node 24 syntax checks and two jsdom integration tests passed. Includes literal rendering, settings, rejected storage, stale imports and single-use model consent. |
| Chrome via Playwright | Passed on desktop (1440 × 1000) and mobile viewport (390 × 844). Checked keyboard open, Escape and focus return, overflow, changed ranks and reset, imports, ratings, Unicode highlights, disputes, JSON round-trip, stale evidence and empty feeds. |
| Notebooks | All 33 code cells across four notebooks ran with site packages disabled. In-process IPython execution saved outputs and validated the notebooks with nbformat. |
| Experiments | Repeated runs of the [scenario script](../scripts/evaluate_scenarios.py) on Python 3.12 produced identical JSON. See [coverage](coverage.md) for the denominators, misses and limitations. |
| Fresh ZIP | Verified all 66 tests, 33 notebook cells, demo validation and the multi-paragraph import from an extracted archive. The Python 3.12 scenario output matched the checkout byte for byte. |
| Code checks | Ruff lint and format checks, JavaScript syntax, Prettier and relative documentation links passed. |
| Distribution | Built a wheel and source distribution using `python -m build --no-isolation` with temporary build tools. Verified the demo, five policies, inspection and web assets from an installed wheel with site packages disabled. |

## Scope

The HTTP tests used a local simulated Chat Completions endpoint and mocked responses. No live model, provider retention policy or independent interpretation quality was evaluated. The scenario labels were authored for development. No reader study was performed. The [research plan](research_protocol.md) describes separate follow-up work.

A Chromium mobile viewport does not cover every device or assistive technology. The notebook checks ran without a separate Jupyter kernel. No remote GitHub Actions run was started. Only a subset of the Python CI matrix was available locally.

An additional archive check picked up macOS Python 3.9.6, below the supported minimum. Compared with Python 3.12, 16 scenario metrics differed by at most 2.23 × 10⁻¹⁶. All orders, coverage counts and findings agreed. Experiment exports record the Python version to make these comparisons easier to audit.
