"""Weighted difficulty score and tier selection."""

from __future__ import annotations

from bisect import bisect_right
from typing import Dict, List, Mapping


def score(features: Mapping[str, float], weights: Mapping[str, float]) -> float:
    total = sum(w for k, w in weights.items() if w > 0)
    if total <= 0:
        return 0.0
    s = sum(max(0.0, w) * float(features.get(k, 0.0)) for k, w in weights.items())
    return round(min(1.0, max(0.0, s / total)), 4)


def pick(score_value: float, thresholds: List[float]) -> int:
    """Index of the tier for a score: one past the number of thresholds at or below it."""
    return bisect_right(thresholds, score_value)


def contributions(features: Mapping[str, float], weights: Mapping[str, float]) -> Dict[str, float]:
    total = sum(w for w in weights.values() if w > 0) or 1.0
    return {k: round(max(0.0, w) * float(features.get(k, 0.0)) / total, 4) for k, w in weights.items()}
