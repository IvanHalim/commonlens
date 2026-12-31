"""Hypothetical topic reinforcement, never a model of real political beliefs."""

from __future__ import annotations

import random
from collections import Counter
from platform import python_version

from . import __version__
from .data import Dataset
from .models import Options, Profile, unit
from .ranking import Engine


def simulate(
    dataset: Dataset,
    profile_id: str | None = None,
    rounds: int = 30,
    seed: int = 42,
    reinforcement: float = 0.15,
) -> dict:
    if isinstance(rounds, bool) or not isinstance(rounds, int) or not 1 <= rounds <= 300:
        raise ValueError("rounds must be an integer between 1 and 300")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    reinforcement = unit(reinforcement, "reinforcement")
    base = dataset.profile(profile_id or dataset.profiles[0].id)
    total = sum(base.interests.values())
    original = {t: base.interests.get(t, 0.0) / total for t in dataset.topics}
    engine = Engine(dataset)
    options = Options(relevance_floor=0.0)
    traces = {}
    for policy in ("engagement", "relevance", "commonlens"):
        rng = random.Random(seed)
        interests = dict(original)
        exposure: Counter = Counter()
        trace = []
        for turn in range(1, rounds + 1):
            profile = Profile(base.id, base.label, interests, base.query)
            feed, _ = engine.rank(policy, profile, min(12, len(dataset.items)), options)
            for row in feed:
                exposure[row.item.topic] += 1
            clicked = None
            # A specified toy behavior rule, not a learned user or a psychological fact.
            # Shared seeds provide reproducible random draws; no observed users are involved.
            if feed and rng.random() >= 0.2:
                weights = [
                    (0.05 + original[x.item.topic] + 0.25 * (x.item.engagement or 0)) / ((index + 1) ** 0.3)
                    for index, x in enumerate(feed)
                ]
                clicked = rng.choices(feed, weights=weights, k=1)[0].item
                interests = {
                    t: (1 - reinforcement) * value + reinforcement * float(t == clicked.topic)
                    for t, value in interests.items()
                }
            n = sum(exposure.values())
            trace.append(
                {
                    "round": turn,
                    "clicked_topic": clicked.topic if clicked else None,
                    "interest_hhi": sum(v * v for v in interests.values()),
                    "exposure_topic_hhi": sum((v / n) ** 2 for v in exposure.values()) if n else None,
                    "exposed_topics": len(exposure),
                    "interest_weights": dict(interests),
                }
            )
        traces[policy] = trace
    return {
        "kind": "hypothetical_simulation",
        "version": __version__,
        "python_version": python_version(),
        "dataset_fingerprint": dataset.fingerprint(),
        "seed": seed,
        "rounds": rounds,
        "reinforcement": reinforcement,
        "profile_id": base.id,
        "assumptions": {
            "abandon_probability": 0.2,
            "engagement_weight_in_click_rule": 0.25,
            "position_exponent": 0.3,
            "repeated_exposure_allowed": True,
            "options": options.__dict__,
        },
        "limitations": "A sensitivity experiment in topic reinforcement. It does not model political beliefs, causal polarization, satisfaction, or real user behavior.",
        "traces": traces,
    }
