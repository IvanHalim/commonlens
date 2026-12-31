"""Create a clean source ZIP containing one commonlens/ directory."""

import argparse
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def release_files(root: Path) -> list[Path]:
    """Use the sdist's explicit public file list. Refuse unsupported manifest rules."""
    root = root.resolve()
    files = set()
    for line in (root / "MANIFEST.in").read_text("utf-8").splitlines():
        fields = line.partition("#")[0].split()
        if not fields:
            continue
        if fields[0] != "include":
            raise ValueError("Use only include directives in the shared release manifest.")
        for pattern in fields[1:]:
            for path in root.glob(pattern):
                if path.is_file() and path.resolve() == path:
                    files.add(path)
    return sorted(files)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default=str(ROOT.parent / "commonlens-v0.5.0.zip"))
    args = parser.parse_args()
    destination = Path(args.output).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    paths = release_files(ROOT)
    if destination in paths:
        parser.error("Choose a ZIP destination outside the release inputs.")
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in paths:
            archive.write(path, Path("commonlens") / path.relative_to(ROOT))
    with zipfile.ZipFile(destination) as archive:
        assert archive.testzip() is None
    print(f"Created {destination.name}: {len(paths)} files, {destination.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
