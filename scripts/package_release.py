"""Create a clean source ZIP containing one commonlens/ directory."""

import argparse
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED = {
    "node_modules",
    "__pycache__",
    "build",
    "dist",
    "outputs",
    ".git",
    ".venv",
    ".ruff_cache",
    ".pytest_cache",
    ".ipynb_checkpoints",
    "playwright-report",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default=str(ROOT.parent / "commonlens-v0.1.0.zip"))
    args = parser.parse_args()
    destination = Path(args.output).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    paths = []
    for path in ROOT.rglob("*"):
        relative = path.relative_to(ROOT)
        if any(part in EXCLUDED or part.endswith(".egg-info") for part in relative.parts):
            continue
        if path.is_file() and path != destination and path.suffix not in (".pyc", ".pyo", ".zip"):
            paths.append(path)
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(paths):
            archive.write(path, Path("commonlens") / path.relative_to(ROOT))
    with zipfile.ZipFile(destination) as archive:
        assert archive.testzip() is None
    print(f"Created {destination.name}: {len(paths)} files, {destination.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
