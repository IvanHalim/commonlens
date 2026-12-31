"""Create a clean source ZIP containing one commonlens/ directory."""

import argparse
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Package project sources only. Never sweep up .env files or private exports.
INCLUDE = (
    "*.md",
    "LICENSE",
    "MANIFEST.in",
    "pyproject.toml",
    "package*.json",
    ".gitignore",
    ".gitattributes",
    ".github/workflows/*.yml",
    "commonlens/*.py",
    "commonlens/data/demo.json",
    "commonlens/web/*.html",
    "commonlens/web/*.css",
    "commonlens/web/*.svg",
    "commonlens/web/*.js",
    "docs/*.md",
    "examples/*.csv",
    "examples/*.json",
    "examples/results/*.csv",
    "examples/results/*.json",
    "notebooks/*.ipynb",
    "scripts/*.py",
    "tests/*.py",
    "tests/*.cjs",
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default=str(ROOT.parent / "commonlens-v0.4.0.zip"))
    args = parser.parse_args()
    destination = Path(args.output).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    paths = [
        path
        for pattern in INCLUDE
        for path in ROOT.glob(pattern)
        if path.is_file()
        and not path.is_symlink()
        and path != destination
        and not path.name.startswith(".env")
    ]
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(paths):
            archive.write(path, Path("commonlens") / path.relative_to(ROOT))
    with zipfile.ZipFile(destination) as archive:
        assert archive.testzip() is None
    print(f"Created {destination.name}: {len(paths)} files, {destination.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
