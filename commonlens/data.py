"""Load JSON bundles and CSV items, with explicit provenance and bounded input."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path

from .models import Item, Profile, string

MAX_ITEMS = 1000
MAX_BYTES = 2_000_000


def reject_constant(value: str):
    raise ValueError(f"JSON constant {value} is not supported")


def json_loads(text: str):
    return json.loads(text, parse_constant=reject_constant)


@dataclass(frozen=True)
class Dataset:
    metadata: dict
    items: tuple[Item, ...]
    profiles: tuple[Profile, ...]

    @property
    def topics(self) -> list[str]:
        return sorted({x.topic for x in self.items})

    def profile(self, profile_id: str) -> Profile:
        for profile in self.profiles:
            if profile.id == profile_id:
                return profile
        raise ValueError(f"unknown profile: {profile_id}")

    def item(self, item_id: str) -> Item:
        for item in self.items:
            if item.id == item_id:
                return item
        raise ValueError("unknown item ID")

    def fingerprint(self) -> str:
        canonical = json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def to_dict(self) -> dict:
        return {
            "schema_version": 1,
            "dataset": self.metadata,
            "items": [x.to_dict() for x in self.items],
            "profiles": [x.to_dict() for x in self.profiles],
        }


def parse_dataset(data: dict) -> Dataset:
    if (
        not isinstance(data, dict)
        or type(data.get("schema_version")) is not int
        or data.get("schema_version") != 1
    ):
        raise ValueError("dataset must be an object with schema_version: 1")
    meta = data.get("dataset")
    if not isinstance(meta, dict):
        raise ValueError("dataset metadata is required")
    metadata = {
        k: string(meta.get(k), f"dataset.{k}", 2000)
        for k in ("id", "title", "kind", "description", "license")
    }
    if metadata["kind"] not in ("synthetic", "curated", "imported"):
        raise ValueError("dataset.kind must be synthetic, curated, or imported")
    raw = data.get("items")
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_ITEMS:
        raise ValueError(f"items must contain between 1 and {MAX_ITEMS} entries")
    items = tuple(Item.from_dict(x) for x in raw)
    if len({x.id for x in items}) != len(items):
        raise ValueError("item IDs must be unique")
    groups = meta.get("rating_groups", sorted({g for x in items for g in x.ratings}))
    if not isinstance(groups, list) or len(groups) > 30 or len(set(map(str, groups))) != len(groups):
        raise ValueError("rating_groups must be a list of at most 30 distinct strings")
    metadata["rating_groups"] = [string(g, "rating group", 100) for g in groups]
    if len(set(metadata["rating_groups"])) != len(groups):
        raise ValueError("rating group names must remain distinct after trimming whitespace")
    groups = metadata["rating_groups"]
    if any(set(x.ratings) - set(groups) for x in items):
        raise ValueError("an item rating refers to a group missing from dataset.rating_groups")
    profiles_raw = data.get("profiles")
    if profiles_raw is None:
        profiles_raw = [
            {
                "id": "reader",
                "label": "Curious reader",
                "interests": {x.topic: 1.0 for x in items},
                "query": "",
            }
        ]
    if not isinstance(profiles_raw, list) or not 1 <= len(profiles_raw) <= 30:
        raise ValueError("profiles must contain between 1 and 30 entries")
    profiles = tuple(Profile.from_dict(x) for x in profiles_raw)
    if len({x.id for x in profiles}) != len(profiles):
        raise ValueError("profile IDs must be unique")
    topics = {x.topic for x in items}
    for profile in profiles:
        if set(profile.interests) - topics:
            raise ValueError(f"profile {profile.id} contains an unknown topic")
    return Dataset(metadata, items, profiles)


def load_demo() -> Dataset:
    return parse_dataset(json_loads(files("commonlens").joinpath("data/demo.json").read_text("utf-8")))


def parse_csv(text: str, title: str = "Imported CSV") -> Dataset:
    # Match Path.read_text for uploads with CRLF inside quoted multiline fields.
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff"), newline=None))
    required = {"id", "title", "body", "source", "topic", "viewpoint", "published_at"}
    if not reader.fieldnames or not required <= set(reader.fieldnames):
        raise ValueError("CSV needs columns: " + ", ".join(sorted(required)))
    rows = []
    for number, row in enumerate(reader, 2):
        if len(rows) >= MAX_ITEMS:
            raise ValueError(f"CSV exceeds {MAX_ITEMS} items")
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"CSV row {number} has the wrong number of fields")
        for key in ("quality", "hostility", "engagement"):
            value = row.get(key, "").strip()
            try:
                row[key] = float(value) if value else None
            except ValueError as exc:
                raise ValueError(f"CSV row {number}: {key} must be numeric or empty") from exc
        try:
            row["ratings"] = json_loads(row.get("ratings", "").strip() or "{}")
            Item.from_dict(row)
        except (ValueError, TypeError) as exc:
            raise ValueError(f"CSV row {number}: {exc}") from exc
        rows.append(row)
    return parse_dataset(
        {
            "schema_version": 1,
            "dataset": {
                "id": "csv-import",
                "title": title,
                "kind": "imported",
                "description": "User-supplied CSV. Provenance and annotations require review.",
                "license": "User-supplied; verify redistribution rights.",
            },
            "items": rows,
        }
    )


def load_dataset(path: str | Path | None = None) -> Dataset:
    if path is None:
        return load_demo()
    path = Path(path)
    if path.stat().st_size > MAX_BYTES:
        raise ValueError(f"dataset exceeds {MAX_BYTES} bytes")
    text = path.read_text("utf-8-sig")
    if path.suffix.lower() == ".csv":
        return parse_csv(text, path.stem)
    return parse_dataset(json_loads(text))
