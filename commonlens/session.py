"""Local reading files and single-passage additions. No storage or inference."""

from __future__ import annotations

import json
from uuid import uuid4

from .data import Dataset, parse_dataset, reject_constant
from .experiment import compare
from .inspection import validate_assessment
from .models import Item, Options, Profile, string
from .ranking import POLICIES

MAX_SESSION_BYTES = 5_000_000
MAX_COLLECTION_BYTES = 1_500_000
FORMAT = "commonlens-session"
_TERMS = "Verify rights for reader additions before sharing."


def _size(data: dict) -> int:
    return len(json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode())


def _fields(data, fields: str, name: str):
    if not isinstance(data, dict) or data.keys() != set(fields.split()):
        raise ValueError(f"Invalid {name}. Expected exactly these fields: {fields}")


def _collection(data: Dataset) -> dict:
    result = data.to_dict()
    if _size(result) > MAX_COLLECTION_BYTES:
        raise ValueError("The normalized collection exceeds 1.5 MB. Use a smaller collection.")
    return result


def _settings(data: Dataset, settings: dict) -> Options:
    """Require values the reading controls can restore without rounding or substitution."""
    _fields(settings, "profile_id query k topics options displayed", "session settings")
    data.profile(settings["profile_id"])
    string(settings["query"], "query", 1000, empty=True)
    if "\r" in settings["query"]:
        raise ValueError("Use LF line breaks in a session query.")
    if type(settings["k"]) is not int or settings["k"] not in (4, 6, 12, 20):
        raise ValueError("Choose 4, 6, 12 or 20 posts per feed.")
    topics = settings["topics"]
    if (
        not isinstance(topics, list)
        or not topics
        or not all(isinstance(t, str) for t in topics)
        or len(set(topics)) != len(topics)
        or set(topics) - set(data.topics)
    ):
        raise ValueError("Session topics must be a nonempty list of distinct collection topics.")
    displayed = settings["displayed"]
    _fields(displayed, "left right", "displayed policies")
    if displayed["left"] not in (*POLICIES, "baseline") or displayed["right"] not in tuple(POLICIES):
        raise ValueError("Choose a supported policy for each feed. Only the left feed accepts baseline.")
    raw = settings["options"]
    if not isinstance(raw, dict) or raw.keys() != Options.__dataclass_fields__.keys():
        raise ValueError("Session must include all ranking options and no extra options.")
    options = Options.from_dict(raw)
    if options.source_cap > 100 or options.min_ratings != Options().min_ratings:
        raise ValueError("The reading controls require a source limit of 0–100 and five minimum ratings.")
    for name, value in options.__dict__.items():
        if isinstance(value, float) and value != round(value * 20) / 20:
            raise ValueError(f"{name} must use steps of 0.05.")
    return options


def _validate(payload: dict) -> tuple[dict, Dataset, Options]:
    if not isinstance(payload, dict) or payload.get("format") != FORMAT:
        raise ValueError("Choose a CommonLens session file. Use Import for a dataset.")
    if type(payload.get("schema_version")) is not int or payload["schema_version"] != 1:
        raise ValueError("Unsupported session schema. This release reads version 1.")
    _fields(payload, "format schema_version version dataset settings assessments", "session")
    string(payload["version"], "CommonLens version", 100)
    data = parse_dataset(payload["dataset"])
    collection = _collection(data)
    if collection != payload["dataset"]:
        raise ValueError("Expected a normalized session dataset. Import plain datasets separately.")
    if any(r.count > 2**53 - 1 for item in data.items for r in item.ratings.values()):
        raise ValueError("Rating counts must be safe integers in a browser session.")
    options = _settings(data, payload["settings"])
    assessments = payload["assessments"]
    if not isinstance(assessments, dict):
        raise ValueError("Session assessments must be an object keyed by item ID.")
    for key, report in assessments.items():
        try:
            validate_assessment(data.item(key), report)
        except ValueError as exc:
            raise ValueError(f"Invalid assessment for {key}: {exc}") from exc
    session = {**payload, "dataset": collection}
    if _size(session) > MAX_SESSION_BYTES:
        raise ValueError("Session exceeds 5 MB. Export individual assessments or use a smaller collection.")
    return session, data, options


def validate_session(payload: dict) -> dict:
    """Validate the full file without running a comparison or an analyzer."""
    return _validate(payload)[0]


def session_request(payload: dict) -> dict:
    """Return a complete replacement only after validating and recomputing all five rankings."""
    session, data, options = _validate(payload)
    settings = session["settings"]
    comparison = compare(
        data,
        profile_id=settings["profile_id"],
        k=settings["k"],
        options=options,
        query=settings["query"],
        topics=settings["topics"],
    )
    return {"session": session, "comparison": comparison}


def decode_session(raw: bytes) -> dict:
    """A duplicate JSON key must not silently replace a saved note or another field."""

    def distinct(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Duplicate field in session JSON.")
        return result

    if len(raw) > MAX_SESSION_BYTES:
        raise ValueError("Choose a session no larger than 5 MB.")
    return json.loads(raw.decode("utf-8-sig"), parse_constant=reject_constant, object_pairs_hook=distinct)


def passage_request(payload: dict) -> dict:
    """Build the first valid collection or extend one while preserving all existing IDs and profiles."""
    _fields(payload, "dataset passage include_topic", "passage request")
    include = payload["include_topic"]
    if type(include) is not bool:
        raise ValueError("Choose whether to include the topic in starting interests.")
    raw = payload["passage"]
    required = {"title", "body", "source", "topic", "published_at"}
    if not isinstance(raw, dict) or not required <= raw.keys() <= required | {"url", "annotation_note"}:
        raise ValueError(
            "Supply title, body, source, topic and publication time. URL and notes are optional."
        )
    string(raw["body"], "body", 12000)
    item = Item.from_dict({**raw, "id": f"passage-{uuid4().hex}"})
    if payload["dataset"] is None:
        if not include:
            raise ValueError("Choose the first topic as a starting interest to create this collection.")
        data = Dataset(
            {
                "id": f"collection-{uuid4().hex}",
                "title": "My reading collection",
                "kind": "imported",
                "description": "Passages, sources and publication dates supplied by the reader.",
                "license": _TERMS,
                "rating_groups": [],
            },
            (),
            (),
        )
    else:
        data = parse_dataset(payload["dataset"])
    metadata = data.metadata
    if metadata["kind"] != "imported" or not metadata["license"].startswith(_TERMS):
        # A personal addition can have different rights from the original items.
        metadata = {
            **metadata,
            "kind": "imported",
            "description": "Reader additions to an existing collection. " + metadata["description"],
            "license": _TERMS + " Original collection terms follow. " + metadata["license"],
        }
    profiles = data.profiles
    selected = None
    if include:
        interests = dict.fromkeys(sorted({*data.topics, item.topic}), 1.0)
        selected = next((p.id for p in profiles if p.interests == interests), None)
        if selected is None:
            selected = f"topics-{uuid4().hex}"
            label = "First topic" if len(interests) == 1 else f"Equal interest · {len(interests)} topics"
            profiles += (Profile(selected, label, interests),)
    extended = Dataset(metadata, (*data.items, item), profiles)
    # Reuse all contract limits, including maximum item and profile counts.
    normalized = _collection(parse_dataset(extended.to_dict()))
    return {"dataset": normalized, "item_id": item.id, "profile_id": selected}
