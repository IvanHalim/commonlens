"""One reproducible interface shared by the browser, CLI and notebooks."""

from __future__ import annotations

import json
from platform import python_version

from . import __version__
from .data import Dataset
from .metrics import evaluate
from .models import Options, string
from .ranking import POLICIES, Engine


def rank_changes(before: list[dict], after: list[dict]) -> list[dict]:
    """Positions in the two realized feeds. None denotes absence from the top k."""
    old = {row["id"]: row["rank"] for row in before}
    new = {row["id"]: row["rank"] for row in after}
    return [
        {"id": key, "before": old.get(key), "after": new.get(key)}
        for key in new | old
        if old.get(key) != new.get(key)
    ]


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
    if engine is not None and engine.dataset != dataset:
        raise ValueError("comparison engine must use the supplied dataset")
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

    def run(policy: str, settings: Options, label: str) -> dict:
        selected, pool = engine.rank(policy, profile, k, settings, query, topics)
        if len(selected) < min(k, len(pool)):
            warnings.append(f"{label} returned fewer items because its source cap is strict.")
        return {
            "label": label,
            "metrics": evaluate(engine, selected, pool, settings, k),
            "items": [x.to_dict(i + 1) for i, x in enumerate(selected)],
        }

    # Keep the reader's filters fixed. Only the ranking settings return to defaults.
    defaults = Options(relevance_floor=options.relevance_floor)
    baseline = run("commonlens", defaults, "Default CommonLens")
    eligible = baseline["metrics"]["eligible"]
    if not eligible["count"]:
        warnings.append(
            "No candidates match the topic and relevance filters. Lower the floor or broaden topics."
        )
    elif eligible["count"] < k:
        warnings.append(
            f"Only {eligible['count']} eligible posts for {k} requested. All feeds will be short."
        )
    if eligible["count"] and len(eligible["perspectives"]) <= 1:
        warnings.append("The eligible pool has fewer than two known topic-specific perspectives.")
    for policy in policies:
        if policy == "commonlens" and options == defaults:
            result = {**baseline, "label": POLICIES[policy]}
        else:
            result = run(policy, options, POLICIES[policy])
        result["changes"] = rank_changes(baseline["items"], result["items"])
        runs[policy] = result
    return {
        "version": __version__,
        "python_version": python_version(),
        "dataset": dataset.metadata,
        "dataset_fingerprint": dataset.fingerprint(),
        "baseline": {**baseline, "policy": "commonlens", "options": defaults.__dict__},
        "request": {
            "profile_id": profile.id,
            "k": k,
            "query": query,
            "effective_query": profile.query if query is None else query,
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
    profile = dataset.profile(profile_id or dataset.profiles[0].id)
    if query is not None:
        query = string(query, "query", 1000, True)
    dataset_id = dataset.fingerprint()
    rows = []
    for exploration in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
        settings = Options.from_dict({**base, "exploration": exploration})
        selected, pool = engine.rank("commonlens", profile, k, settings, query, topics)
        metrics = evaluate(engine, selected, pool, settings, k)
        recipe = {
            "policy": "commonlens",
            "profile_id": profile.id,
            "k": k,
            "topics": topics,
            "query": query,
            "options": settings.__dict__,
        }
        rows.append(
            {
                "exploration": exploration,
                **{key: value for key, value in metrics.items() if not isinstance(value, dict)},
                "repeated": metrics["selected"]["repeated"],
                "version": __version__,
                "python_version": python_version(),
                "dataset_fingerprint": dataset_id,
                "recipe": json.dumps(recipe, sort_keys=True),
            }
        )
    return rows
