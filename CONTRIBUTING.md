# Contributing to CommonLens

Start with a concrete question, a baseline and a result that could contradict your hypothesis. Keep the default experience local and free of mandatory external services.

## Development

```bash
python -m unittest discover -s tests -v
python scripts/check_notebooks.py
```

Optional tooling is installed with `python -m pip install -e ".[dev,notebooks,browser]"`. Use `ruff check commonlens tests scripts` and `ruff format commonlens tests scripts`. Browser checks live in `scripts/smoke_browser.py`.

The package uses a flat layout so the demo runs directly from an extracted archive. Packaged JSON and browser assets are declared in `pyproject.toml`. Verify that a built wheel can load the demo and serve assets before releasing a packaging change.

## Changes worth explaining

- Why a ranking objective changes and which alternatives were compared.
- How a new data source was collected, licensed and annotated.
- Whether evaluation uses independent labels or reuses the ranking objective.
- What missing data means and which behavior a default encodes.
- Which experiments failed or revealed a trade-off.

Keep score explanations faithful to the actual calculation. Add meaningful behavioral tests for changes to ranking, import validation, metric definitions or experiment reproducibility. Do not add a test that merely asserts a handpicked headline result on the synthetic corpus.

## Rebuilding fixtures

```bash
python scripts/build_demo.py
python scripts/build_notebooks.py
```

The notebook builder creates clean notebooks without outputs. Run the notebooks to refresh saved results after changing them. Generated notebooks must remain readable and executable from the project root or the `notebooks` directory.

## Suggested extensions

Local embeddings, independently evaluated labels, source alias resolution and richer uncertainty handling could be useful. Keep each optional and compare it against the transparent baseline. A documented export adapter could connect the project with Influence Observatory; no such integration is currently implemented.

