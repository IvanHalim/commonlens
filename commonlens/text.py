"""Small auditable TF-IDF implementation; no downloaded model or API required."""

from __future__ import annotations

import math
import re
from collections import Counter

STOP_WORDS = frozenset(
    "a an and are as at be by for from has have in is it its of on or that the their this to was were will with would should could can our we they you your".split()
)


def tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"\b[^\W\d_]{2,}\b", text.casefold()) if t not in STOP_WORDS]


def cosine(a: dict[str, float], b: dict[str, float]) -> float:
    # Vectors produced by Tfidf.transform are already L2-normalized.
    if len(a) > len(b):
        a, b = b, a
    return min(1.0, max(0.0, sum(v * b.get(t, 0.0) for t, v in a.items())))


class Tfidf:
    def __init__(self, documents: list[str]):
        frequencies = Counter(token for text in documents for token in set(tokenize(text)))
        self.idf = {t: math.log((1 + len(documents)) / (1 + n)) + 1 for t, n in frequencies.items()}
        self.vectors = [self.transform(text) for text in documents]

    def transform(self, text: str) -> dict[str, float]:
        counts = Counter(tokenize(text))
        values = {t: (1 + math.log(n)) * self.idf[t] for t, n in counts.items() if t in self.idf}
        norm = math.sqrt(sum(v * v for v in values.values()))
        return {t: v / norm for t, v in values.items()} if norm else {}
