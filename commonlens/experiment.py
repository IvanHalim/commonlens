"""One reproducible interface shared by the browser, CLI and notebooks."""

from __future__ import annotations

import hashlib
import json

from . import __version__
from .data import Dataset
from .metrics import evaluate
from .models import Options, string
from .ranking import POLICIES, Engine


def compare(
    dataset: Dataset,
    profile_id: str | None = None,
    k: int = 12,
    options: Options | None = None,
    query: str | None = None,
    topics: list[str] | None = None,
    policies: list[str] | None = None,
    engine: Engine | None = None,
) -> dict:
    options = Options.from_dict((options or Options()).__dict__)
    if query is not None:
        query = string(query, "query", 1000, True)
    profile = dataset.profile(profile_id or dataset.profiles[0].id)
    policies = list(POLICIES) if policies is None else policies
    if not isinstance(policies, list) or not policies or len(policies) > len(POLICIES):
        raise ValueError("policies must be a nonempty list of at most five policy names")
    if any(not isinstance(p, str) for p in policies) or len(set(policies)) != len(policies):
        raise ValueError("policy names must be distinct strings")
    engine = engine or Engine(dataset)
    runs = {}
    warnings = [
        "Exposure metrics describe the selected content; they do not establish learning or reduced polarization."
    ]
    if dataset.metadata["kind"] == "synthetic":
        warnings.append(
            "All demo posts, sources, annotations and audience ratings are fictional design fixtures."
        )
    if any(x.quality is None or x.hostility is None for x in dataset.items):
        warnings.append(
            "Missing annotations contribute zero to ranking; inspect annotation coverage before comparing means."
        )
    for policy in policies:
        selected, pool = engine.rank(policy, profile, k, options, query, topics)
        runs[policy] = {
            "label": POLICIES[policy],
            "metrics": evaluate(engine, selected, pool, options),
            "items": [x.to_dict(i + 1) for i, x in enumerate(selected)],
        }
        if len(selected) < min(k, len(pool)):
            warnings.append(f"{POLICIES[policy]} returned fewer items because its source cap is strict.")
        if not pool:
            warnings.append(
                "No candidates match the topic and relevance filters. Lower the floor or broaden topics."
            )
    fingerprint = hashlib.sha256(
        json.dumps(dataset.to_dict(), sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()
    return {
        "version": __version__,
        "dataset": dataset.metadata,
        "dataset_fingerprint": fingerprint,
        "request": {
            "profile_id": profile.id,
            "k": k,
            "query": query,
            "topics": topics,
            "options": options.__dict__,
            "policies": policies,
        },
        "warnings": list(dict.fromkeys(warnings)),
        "runs": runs,
    }


def sweep(
    dataset: Dataset,
    profile_id: str | None = None,
    k: int = 12,
    options: Options | None = None,
    query: str | None = None,
    topics: list[str] | None = None,
) -> list[dict]:
    engine = Engine(dataset)
    base = dict((options or Options()).__dict__)
    rows = []
    for exploration in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
        settings = Options.from_dict({**base, "exploration": exploration})
        result = compare(
            dataset,
            profile_id,
            k,
            settings,
            query=query,
            topics=topics,
            policies=["commonlens"],
            engine=engine,
        )
        metrics = result["runs"]["commonlens"]["metrics"]
        rows.append(
            {"exploration": exploration, **{k: v for k, v in metrics.items() if not isinstance(v, dict)}}
        )
    return rows
