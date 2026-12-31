"""Check the frozen public reading sample offline, optionally against 16 GOV.UK records."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from commonlens.data import load_dataset
from scripts.inspection_evaluation import check_manifest

DATASET = "000897fb44d24b9eb6b66ec0ada5fddac6762fced0b3bcd2809da3252694ef87"
MANIFEST = "e27f76b9e98f0e2bf75f2ef23684fe62d08bcd57b6eba4325712292dc0fa482a"
SITE = "https://www.gov.uk"
BLOCKED = {"ul", "ol", "table", "blockquote", "figure", "aside", "pre"}
BREAKS = BLOCKED | {"h1", "h2", "h3", "h4", "h5", "h6", "hr", "img", "div"}


class Prose(HTMLParser):
    """Count even excluded paragraphs so a boundary is traceable to details.body."""

    def __init__(self):
        super().__init__()
        self.paragraphs = []
        self.section = self.blocked = 0
        self.parts = None

    def handle_starttag(self, tag, attrs):
        if tag in BREAKS:
            self.section += 1
        if tag in BLOCKED:
            self.blocked += 1
        if tag == "p":
            self.parts = []
        elif tag == "br" and self.parts is not None:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in BLOCKED:
            self.blocked -= 1
        if tag == "p" and self.parts is not None:
            text = " ".join("".join(self.parts).split())
            section = self.section if not self.blocked and text else None
            self.paragraphs.append((section, text))
            self.parts = None

    def handle_data(self, data):
        if self.parts is not None:
            self.parts.append(data)


def excerpt(html, boundaries):
    parser = Prose()
    parser.feed(html)
    parser.close()
    match = re.fullmatch(r"p (\d+)-(\d+) of (\d+)", boundaries)
    if not match:
        raise ValueError("Expected one inclusive paragraph range")
    lo, hi, total = map(int, match.groups())
    if not 1 <= lo <= hi <= total == len(parser.paragraphs):
        raise ValueError(f"Source paragraphs differ from {boundaries}")
    block = parser.paragraphs[lo - 1 : hi]
    if any(section is None or section != block[0][0] for section, _ in block):
        raise ValueError("Range crosses a section or includes excluded material")
    return "\n\n".join(text for _, text in block)


def verify_source(doc, case, item):
    orgs = [org["title"].strip() for org in doc["links"]["organisations"]]
    provenance = case["provenance"]
    if (
        doc["content_id"] != case["document_id"]
        or doc["locale"] != case["language"]
        or doc["document_type"] != case["context"]
        or doc["title"] != item.title
        or SITE + doc["base_path"] != item.url
        or doc["first_published_at"] != item.published_at
        or not orgs
        or orgs[0] != item.source
        or " and ".join(orgs) + " (GOV.UK)" != provenance["attribution"]
        or excerpt(doc["details"]["body"], provenance["boundaries"]) != item.body
    ):
        raise ValueError(f"Source differs for {item.id}. Retain the original freeze and check for edits.")


def verify(examples, sources=None, acquire=False):
    dataset = load_dataset(examples / "public_reading.json")
    manifest = json.loads((examples / "public_manifest.json").read_text("utf-8"))
    digest = hashlib.sha256(json.dumps(manifest, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    if dataset.fingerprint() != DATASET or digest != MANIFEST:
        raise ValueError("Dataset or manifest differs from the pre-analysis freeze")
    check_manifest(dataset, manifest)
    if acquire:
        if sources.resolve().is_relative_to(ROOT):
            raise ValueError("Use a fresh private directory outside the project for full records")
        sources.mkdir(mode=0o700)
    documents = {}
    for case in manifest["cases"]:
        item = dataset.item(case["id"])
        key = case["document_id"]
        if sources is None:
            continue
        if key not in documents:
            path = sources / f"{key}.json"
            if acquire:
                # Only frozen URLs. Do not load curl configuration or follow redirects.
                data = subprocess.check_output(
                    [
                        "curl",
                        "-q",
                        "-fsS",
                        "--max-time",
                        "30",
                        SITE + "/api/content" + item.url.removeprefix(SITE),
                    ]
                )
                with path.open("xb") as output:
                    output.write(data)
            documents[key] = json.loads(path.read_bytes())
        verify_source(documents[key], case, item)
    return len(dataset.items), len(documents)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--sources", type=Path, help="Compare cached Content API records offline")
    group.add_argument(
        "--acquire", type=Path, help="Download and check in a NEW external directory using curl"
    )
    args = parser.parse_args()
    try:
        count, checked = verify(ROOT / "examples", args.sources or args.acquire, args.acquire is not None)
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    print(f"Verified {count} frozen passages and manifest. Source records compared separately: {checked}.")


if __name__ == "__main__":
    main()
