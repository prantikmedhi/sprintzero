"""Fit routing thresholds to a labelled eval set from your own domain."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import Config
from .features import extract
from .replay import read_jsonl, split_record
from .scorer import pick, score


@dataclass
class TuneResult:
    thresholds: List[float]
    previous: List[float]
    n: int
    recall: float  # share of items needing tier >= k that were routed to tier >= k (worst boundary)
    accuracy: float
    over_routed: float  # share routed above their label (costly but safe)
    under_routed: float  # share routed below their label (cheap but risky)
    confusion: Dict[str, Dict[str, int]] = field(default_factory=dict)
    savings_share: float = 0.0  # share of items sent below the top tier


def load_eval(cfg: Config, path: str | Path) -> List[tuple]:
    names = [t.name for t in cfg.tiers]
    items = []
    for line, obj in read_jsonl(path):
        label = obj.get("label") or obj.get("tier") or obj.get("needs")
        if label is None and "pass_small" in obj:
            label = names[0] if obj["pass_small"] else names[-1]
        if isinstance(label, bool):
            label = names[-1] if label else names[0]
        if label not in names:
            raise ValueError(f"{path}:{line}: label must be one of {names} (got {label!r})")
        body, _, headers = split_record(obj)
        if not body.get("messages"):
            raise ValueError(f"{path}:{line}: needs 'messages'")
        s = score(extract(body, headers, cfg.routing), cfg.routing.weights)
        items.append((s, names.index(label)))
    if not items:
        raise ValueError(f"{path}: no items")
    return items


def evaluate(cfg: Config, items: List[tuple], thresholds: List[float]) -> TuneResult:
    names = [t.name for t in cfg.tiers]
    conf = {a: {b: 0 for b in names} for a in names}
    correct = over = under = 0
    for s, lab in items:
        got = pick(s, thresholds)
        conf[names[lab]][names[got]] += 1
        correct += got == lab
        over += got > lab
        under += got < lab
    recalls = []
    for k in range(1, len(names)):
        need = [(s, lab) for s, lab in items if lab >= k]
        if need:
            recalls.append(sum(1 for s, _ in need if pick(s, thresholds) >= k) / len(need))
    n = len(items)
    below_top = sum(1 for s, _ in items if pick(s, thresholds) < len(names) - 1)
    return TuneResult(list(thresholds), list(cfg.routing.thresholds), n, min(recalls) if recalls else 1.0,
                      correct / n, over / n, under / n, conf, below_top / n)


def tune(cfg: Config, path: str | Path, target_recall: float = 0.95) -> TuneResult:
    """For each boundary k, the highest threshold that still sends `target_recall` of the items
    labelled at tier k or above to tier k or above. Higher thresholds mean more traffic stays cheap."""
    items = load_eval(cfg, path)
    out: List[float] = []
    for k in range(1, len(cfg.tiers)):
        need = sorted(s for s, lab in items if lab >= k)
        if not need:
            out.append(1.0)
            continue
        allowed_misses = min(len(need) - 1, max(0, int((1 - target_recall) * len(need) + 1e-9)))
        t = need[allowed_misses]  # scores below t are misses; exactly allowed_misses of them
        out.append(round(max(0.0, t - 1e-4), 4))
    # keep boundaries ascending by lowering earlier ones: a lower threshold only raises recall at that boundary,
    # whereas raising a later one (the previous approach) could drop recall below the target.
    for i in range(len(out) - 2, -1, -1):
        out[i] = min(out[i], out[i + 1])
    return evaluate(cfg, items, out)
