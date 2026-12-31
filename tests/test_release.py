"""Only named public data files belong in a source release."""

import shutil
import tempfile
import unittest
from pathlib import Path

from scripts.package_release import ROOT, release_files


class ReleaseFiles(unittest.TestCase):
    def test_public_study_is_included_without_working_material(self):
        public = {
            "MANIFEST.in",
            "examples/public_reading.json",
            "examples/public_manifest.json",
            "examples/results/public_offline.json",
            "examples/reading_reviews.json",  # Deliberately fabricated v0.4 test judgments.
            "commonlens/data/demo.json",
            "docs/review.md",
            "scripts/verify_public.py",
        }
        private = {
            ".env",
            "packet.md",
            "docs/first-pass.md",
            "examples/reviews.json",
            "examples/responses.csv",
            "examples/results/checkpoint.json",
            "commonlens/data/private.json",
            "commonlens/web/packet.html",
            "notebooks/private.ipynb",
            "outputs/packet.json",
        }
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            for name in public | private:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            shutil.copyfile(ROOT / "MANIFEST.in", root / "MANIFEST.in")
            actual = {path.relative_to(root).as_posix() for path in release_files(root)}
            self.assertEqual(actual, public)
