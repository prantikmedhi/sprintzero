"""Price a day of logged requests both ways without sending any traffic."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterator, List, Mapping, Optional, Tuple

from .config import Config
from .features import estimate_tokens, extract
from .quality import answer_text
from .scorer import pick, score


def read_jsonl(path: str | Path) -> Iterator[Tuple[int, Dict[str, Any]]]:
    with open(path, encoding="utf-8") as fh:
        for i, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except ValueError as e:
                raise ValueError(f"{path}:{i}: not valid JSON ({e})") from None
            if not isinstance(obj, dict):
                raise ValueError(f"{path}:{i}: each line must be a JSON object")
            yield i, obj


def split_record(obj: Mapping[str, Any]) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]], Dict[str, str]]:
    """Accepts a bare request body, {request, response}, or the OpenAI Batch API shape {body} / {response: {body}}."""
    headers = {str(k): str(v) for k, v in (obj.get("headers") or {}).items()}
    if "messages" in obj:
        return dict(obj), None, headers
    req = obj.get("request") or obj.get("body") or {}
    if isinstance(req, dict) and "body" in req and "messages" not in req:
        req = req["body"]
    resp = obj.get("response")
    if isinstance(resp, dict) and "body" in resp and "choices" not in resp:
        resp = resp["body"]
    return dict(req), (dict(resp) if isinstance(resp, dict) else None), headers


@dataclass
class ReplayResult:
    requests: int = 0
    skipped: int = 0
    by_tier: Dict[str, int] = field(default_factory=dict)
    baseline_usd: float = 0.0
    routed_usd: float = 0.0
    escalation_usd: float = 0.0
    estimated_outputs: int = 0
    rows: List[Dict[str, Any]] = field(default_factory=list)

    @property
    def total_usd(self) -> float:
        return self.routed_usd + self.escalation_usd

    @property
    def saved_usd(self) -> float:
        return self.baseline_usd - self.total_usd

    @property
    def saved_pct(self) -> float:
        return 100 * self.saved_usd / self.baseline_usd if self.baseline_usd else 0.0

    def as_dict(self) -> Dict[str, Any]:
        return {
            "requests": self.requests, "skipped": self.skipped, "by_tier": self.by_tier,
            "baseline_usd": round(self.baseline_usd, 6), "routed_usd": round(self.routed_usd, 6),
            "escalation_usd": round(self.escalation_usd, 6), "total_usd": round(self.total_usd, 6),
            "saved_usd": round(self.saved_usd, 6), "saved_pct": round(self.saved_pct, 2),
            "estimated_outputs": self.estimated_outputs,
        }


def replay(cfg: Config, path: str | Path, escalation_rate: float = 0.0, default_output_tokens: int = 300, keep_rows: bool = False) -> ReplayResult:
    res = ReplayResult(by_tier={t.name: 0 for t in cfg.tiers})
    top = cfg.top
    for _, obj in read_jsonl(path):
        body, resp, headers = split_record(obj)
        if not isinstance(body.get("messages"), list) or not body["messages"]:
            res.skipped += 1
            continue
        feats = extract(body, headers, cfg.routing)
        s = score(feats, cfg.routing.weights)
        idx = pick(s, cfg.routing.thresholds) if len(cfg.tiers) > 1 else 0
        tier = cfg.tiers[idx]
        u = (resp or {}).get("usage") or {}
        pt = int(u.get("prompt_tokens") or feats["_tokens"])
        if u.get("completion_tokens") is not None:
            ct = int(u["completion_tokens"])
        elif resp and answer_text(resp):
            ct = estimate_tokens(answer_text(resp))
            res.estimated_outputs += 1
        else:
            mt = body.get("max_tokens") or body.get("max_completion_tokens")
            ct = min(int(mt), default_output_tokens) if mt else default_output_tokens
            res.estimated_outputs += 1
        base = top.price.cost(pt, ct)
        cost = tier.price.cost(pt, ct)
        esc = escalation_rate * base if idx < len(cfg.tiers) - 1 else 0.0
        res.requests += 1
        res.by_tier[tier.name] += 1
        res.baseline_usd += base
        res.routed_usd += cost
        res.escalation_usd += esc
        if keep_rows:
            res.rows.append({"score": s, "tier": tier.name, "prompt_tokens": pt, "completion_tokens": ct, "cost_usd": cost, "baseline_usd": base})
    return res
