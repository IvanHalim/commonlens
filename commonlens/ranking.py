"""Deterministic baselines and a decomposable, greedy CommonLens ranker."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from .data import Dataset
from .models import Item, Options, Profile, fingerprint, timestamp
from .text import Tfidf, cosine

POLICIES = {
    "chronological": "Chronological",
    "engagement": "Engagement proxy",
    "relevance": "Relevance only",
    "diversity": "Text diversity (MMR)",
    "commonlens": "CommonLens",
}


def bridge_score(item: Item, groups: list[str], min_ratings: int = 5) -> tuple[float, float]:
    """Conservative approval proxy. Missing groups provide no evidence of bridging."""
    supported = [
        item.ratings[g].mean for g in groups if g in item.ratings and item.ratings[g].count >= min_ratings
    ]
    coverage = len(supported) / len(groups) if groups else 0.0
    score = min(supported) * coverage if len(supported) >= 2 else 0.0
    return score, coverage


@dataclass
class RankedItem:
    item: Item
    score: float
    relevance: float
    components: dict[str, float]
    explanations: list[str]

    def to_dict(self, rank: int) -> dict:
        return {
            **self.item.to_dict(),
            "text_fingerprint": fingerprint(self.item),
            "rank": rank,
            "score": self.score,
            "relevance": self.relevance,
            "components": self.components,
            "explanations": self.explanations,
        }


class Engine:
    def __init__(self, dataset: Dataset):
        self.dataset = dataset
        self.items = {x.id: x for x in dataset.items}
        texts = [f"{x.title} {x.title} {x.body} {x.topic}" for x in dataset.items]
        self.tfidf = Tfidf(texts)
        self.vectors = dict(zip(self.items, self.tfidf.vectors))

    def relevances(self, profile: Profile, query: str | None = None) -> dict[str, float]:
        vector = self.tfidf.transform(profile.query if query is None else query)
        return {
            x.id: 0.65 * profile.interests.get(x.topic, 0.0) + 0.35 * cosine(self.vectors[x.id], vector)
            for x in self.dataset.items
        }

    def candidates(
        self, relevance: dict[str, float], topics: list[str] | None, options: Options
    ) -> list[Item]:
        if topics is not None:
            if not isinstance(topics, list) or any(not isinstance(t, str) for t in topics):
                raise ValueError("topics must be a list of topic names")
            if set(topics) - set(self.dataset.topics):
                raise ValueError("unknown topic in filter")
        return [
            x
            for x in self.dataset.items
            if (not topics or x.topic in topics) and relevance[x.id] >= options.relevance_floor
        ]

    def rank(
        self,
        policy: str,
        profile: Profile,
        k: int = 12,
        options: Options | None = None,
        query: str | None = None,
        topics: list[str] | None = None,
    ) -> tuple[list[RankedItem], list[Item]]:
        if policy not in POLICIES:
            raise ValueError(f"unknown policy: {policy}")
        if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= 100:
            raise ValueError("k must be an integer between 1 and 100")
        options = Options.from_dict((options or Options()).__dict__)
        relevance = self.relevances(profile, query)
        pool = self.candidates(relevance, topics, options)
        if policy in ("chronological", "engagement", "relevance"):
            if policy == "chronological":

                def key(x):
                    return timestamp(x.published_at).timestamp()

                explanation = "Ordered by the supplied publication time."
            elif policy == "engagement":

                def key(x):
                    return x.engagement if x.engagement is not None else 0.0

                explanation = "Ordered by supplied engagement proxy; this is not a production platform model."
            else:

                def key(x):
                    return relevance[x.id]

                explanation = "0.65 × declared topic interest + 0.35 × query text similarity."
            chosen = sorted(pool, key=lambda x: (-key(x), x.id))[:k]
            return [
                RankedItem(x, key(x), relevance[x.id], {policy: key(x)}, [explanation]) for x in chosen
            ], pool

        chosen: list[RankedItem] = []
        remaining = {x.id: x for x in pool}
        sources: Counter = Counter()
        positions: set[tuple[str, str]] = set()
        while remaining and len(chosen) < k:
            scored = []
            for item in remaining.values():
                if (
                    policy == "commonlens"
                    and options.source_cap
                    and sources[item.source] >= options.source_cap
                ):
                    continue
                similarity = max(
                    (cosine(self.vectors[item.id], self.vectors[x.item.id]) for x in chosen), default=0.0
                )
                novelty = 1 - similarity
                components = {"relevance": (1 - options.exploration) * relevance[item.id]}
                if policy == "diversity":
                    components["text_novelty"] = options.exploration * novelty
                    explanations = [
                        "Balances declared relevance with TF-IDF novelty relative to earlier selections."
                    ]
                else:
                    new_source = float(not sources[item.source])
                    new_position = float(
                        item.viewpoint != "unspecified" and (item.topic, item.viewpoint) not in positions
                    )
                    bridge, _ = bridge_score(
                        item, self.dataset.metadata["rating_groups"], options.min_ratings
                    )
                    components.update(
                        {
                            "text_novelty": options.exploration * 0.5 * novelty,
                            "source_novelty": options.exploration * 0.25 * new_source,
                            "perspective_novelty": options.exploration * 0.25 * new_position,
                            "evidence": options.evidence_weight * (item.quality or 0.0),
                            "cross_audience": options.bridge_weight * bridge,
                            "hostility": -options.hostility_penalty * (item.hostility or 0.0),
                        }
                    )
                    explanations = [f"Declared relevance contributes {components['relevance']:.3f}."]
                    if new_source and options.exploration:
                        explanations.append("Introduces a source not yet represented in this feed.")
                    if new_position and options.exploration:
                        explanations.append(
                            "Introduces a supplied topic-specific perspective not yet represented."
                        )
                    if bridge and options.bridge_weight:
                        explanations.append(
                            "Has supported approval across at least two supplied audience panels."
                        )
                    if item.quality is None or item.hostility is None:
                        explanations.append(
                            "Some annotations are missing; no truth or safety judgment is inferred."
                        )
                    else:
                        explanations.append(
                            "Evidence and hostility terms use supplied annotations, not automated fact checks."
                        )
                score = sum(components.values())
                scored.append(RankedItem(item, score, relevance[item.id], components, explanations))
            if not scored:
                break
            best = min(scored, key=lambda x: (-x.score, x.item.id))
            chosen.append(best)
            sources[best.item.source] += 1
            positions.add((best.item.topic, best.item.viewpoint))
            del remaining[best.item.id]
        return chosen, pool
