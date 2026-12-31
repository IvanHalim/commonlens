"""Validated data contracts. Annotations are supplied evidence, not inferred truth."""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


def unit(value: Any, name: str, optional: bool = False) -> float | None:
    if value is None and optional:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number between 0 and 1")
    if not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError(f"{name} must be finite and between 0 and 1")
    return float(value)


def string(value: Any, name: str, limit: int = 500, empty: bool = False) -> str:
    if not isinstance(value, str) or (not empty and not value.strip()) or len(value) > limit:
        raise ValueError(
            f"{name} must be {'a' if empty else 'a nonempty'} string of at most {limit} characters"
        )
    # JSON escapes can otherwise smuggle lone surrogates past UTF-8 decoding.
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError(f"{name} must be valid Unicode") from exc
    return value.strip()


def timestamp(value: str) -> datetime:
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError("published_at must be an ISO 8601 timestamp with a timezone") from exc
    if result.tzinfo is None:
        raise ValueError("published_at needs an explicit timezone, for example 2026-01-01T00:00:00Z")
    return result.astimezone(timezone.utc)


@dataclass(frozen=True)
class Rating:
    mean: float
    count: int

    @classmethod
    def from_dict(cls, data: dict) -> Rating:
        if not isinstance(data, dict):
            raise ValueError("each audience rating must be an object with mean and count")
        count = data.get("count")
        if isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise ValueError("rating count must be a positive integer")
        return cls(unit(data.get("mean"), "rating.mean"), count)


@dataclass(frozen=True)
class Item:
    id: str
    title: str
    body: str
    source: str
    topic: str
    viewpoint: str
    published_at: str
    quality: float | None = None
    hostility: float | None = None
    engagement: float | None = None
    ratings: dict[str, Rating] = field(default_factory=dict)
    annotation_note: str = ""
    url: str = ""
    source_family: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> Item:
        if not isinstance(data, dict):
            raise ValueError("each item must be a JSON object")
        required = {
            key: string(data.get(key), key, 200 if key == "title" else 100)
            for key in ("id", "title", "source", "topic")
        }
        body = string(data.get("body", ""), "body", 12000, empty=True)
        viewpoint = string(data.get("viewpoint", "unspecified"), "viewpoint", 100)
        date = string(data.get("published_at"), "published_at", 60)
        timestamp(date)
        ratings = data.get("ratings", {})
        if not isinstance(ratings, dict) or len(ratings) > 30:
            raise ValueError("ratings must be an object with at most 30 audience groups")
        parsed = {string(k, "audience group", 100): Rating.from_dict(v) for k, v in ratings.items()}
        url = string(data.get("url", ""), "url", 2000, empty=True)
        if url and not url.startswith(("https://", "http://")):
            raise ValueError("url must begin with https:// or http://")
        return cls(
            **required,
            body=body,
            viewpoint=viewpoint,
            published_at=date,
            quality=unit(data.get("quality"), "quality", True),
            hostility=unit(data.get("hostility"), "hostility", True),
            engagement=unit(data.get("engagement"), "engagement", True),
            ratings=parsed,
            annotation_note=string(data.get("annotation_note", ""), "annotation_note", 2000, True),
            url=url,
            source_family=string(data.get("source_family", ""), "source_family", 100, True),
        )

    def to_dict(self) -> dict:
        result = {
            **self.__dict__,
            "ratings": {k: {"mean": v.mean, "count": v.count} for k, v in self.ratings.items()},
        }
        if not self.source_family:
            # Keep v1 dataset fingerprints and local feedback keys stable.
            del result["source_family"]
        return result


def item_text(item: Item) -> str:
    return item.title + "\n\n" + item.body


def fingerprint(item: Item) -> str:
    return hashlib.sha256(item_text(item).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Profile:
    id: str
    label: str
    interests: dict[str, float]
    query: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> Profile:
        if not isinstance(data, dict) or not isinstance(data.get("interests"), dict):
            raise ValueError("profile must include an interests object")
        interests = {
            string(k, "interest topic", 100): unit(v, "interest") for k, v in data["interests"].items()
        }
        if not interests or not any(interests.values()):
            raise ValueError("a profile needs at least one positive topic interest")
        return cls(
            string(data.get("id"), "profile id", 100),
            string(data.get("label"), "profile label", 100),
            interests,
            string(data.get("query", ""), "query", 1000, True),
        )

    def to_dict(self) -> dict:
        return dict(self.__dict__)


@dataclass(frozen=True)
class Options:
    exploration: float = 0.35
    evidence_weight: float = 0.15
    hostility_penalty: float = 0.25
    bridge_weight: float = 0.10
    relevance_floor: float = 0.05
    source_cap: int = 3
    min_ratings: int = 5

    @classmethod
    def from_dict(cls, data: dict | None = None) -> Options:
        data = {} if data is None else data
        if not isinstance(data, dict):
            raise ValueError("options must be an object")
        unknown = set(data) - set(cls.__dataclass_fields__)
        if unknown:
            raise ValueError(f"unknown option: {', '.join(sorted(unknown))}")
        values = dict(cls().__dict__)
        for key, value in data.items():
            if key in ("source_cap", "min_ratings"):
                lower = 0 if key == "source_cap" else 1
                if isinstance(value, bool) or not isinstance(value, int) or not lower <= value <= 1000:
                    raise ValueError(f"{key} must be an integer between {lower} and 1000")
                values[key] = value
            else:
                values[key] = unit(value, key)
        return cls(**values)
