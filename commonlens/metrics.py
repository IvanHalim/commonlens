"""Descriptive exposure metrics. These do not measure causal depolarization."""

from __future__ import annotations

import math
from collections import Counter
from itertools import combinations

from .models import Options
from .ranking import Engine, RankedItem, bridge_score
from .text import cosine


def mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def evaluate(engine: Engine, ranked: list[RankedItem], pool: list, options: Options) -> dict:
    n = len(ranked)
    items = [x.item for x in ranked]
    sources = Counter(x.source for x in items)
    fractions = [v / n for v in sources.values()] if n else []
    source_hhi = sum(p * p for p in fractions) if n else None
    entropy = -sum(p * math.log(p) for p in fractions) / math.log(n) if n > 1 else 0.0
    positions = {(x.topic, x.viewpoint) for x in items if x.viewpoint != "unspecified"}
    available = {(x.topic, x.viewpoint) for x in pool if x.viewpoint != "unspecified"}
    pairs = list(combinations(items, 2))
    diversity = mean([1 - cosine(engine.vectors[a.id], engine.vectors[b.id]) for a, b in pairs])
    quality = [x.quality for x in items if x.quality is not None]
    hostility = [x.hostility for x in items if x.hostility is not None]
    return {
        "count": n,
        "candidate_count": len(pool),
        "mean_relevance": mean([x.relevance for x in ranked]),
        "unique_sources": len(sources),
        "source_hhi": source_hhi,
        "source_evenness": entropy,
        "unique_topics": len({x.topic for x in items}),
        "unique_perspectives": len(positions),
        "perspective_coverage": len(positions) / len(available) if available else None,
        "perspective_annotation_coverage": sum(x.viewpoint != "unspecified" for x in items) / n if n else 0.0,
        "text_diversity": diversity,
        "mean_quality": mean(quality),
        "quality_annotation_coverage": len(quality) / n if n else 0.0,
        "mean_hostility": mean(hostility),
        "hostility_annotation_coverage": len(hostility) / n if n else 0.0,
        "mean_bridge_proxy": mean(
            [bridge_score(x, engine.dataset.metadata["rating_groups"], options.min_ratings)[0] for x in items]
        ),
        "source_distribution": dict(sorted(sources.items())),
        "topic_distribution": dict(sorted(Counter(x.topic for x in items).items())),
        "perspective_distribution": dict(
            sorted(
                Counter(f"{x.topic} / {x.viewpoint}" for x in items if x.viewpoint != "unspecified").items()
            )
        ),
    }
