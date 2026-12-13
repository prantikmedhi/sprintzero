"""Cheap request features, read before any model is called. Each value is normalised to 0..1."""

from __future__ import annotations

import math
import re
from typing import Any, Dict, Iterable, Mapping, Optional

from .config import Routing

_CODE_LINE = re.compile(
    r"^\s*(def |class |import |from \S+ import|function |const |let |var |public |private |#include|"
    r"SELECT |INSERT |UPDATE |CREATE |return |if \(|for \(|while \(|}\s*$|{\s*$|.*;\s*$|@@ |[+-]{3} )",
    re.IGNORECASE,
)
_REASONING = re.compile(
    r"\b(prove|proof|derive|theorem|step[- ]by[- ]step|reason(?:ing)?|analy[sz]e|analysis|refactor|architect\w*|"
    r"debug|root cause|optimi[sz]e|trade-?offs?|design|algorithm|complexity|edge cases?|plan|strategy|"
    r"compare|evaluate|critique|multi-?step|reconcile|legal|contract|diagnos\w*|security|vulnerab\w*)\b",
    re.IGNORECASE,
)


def _dict(v: Any) -> Mapping[str, Any]:
    return v if isinstance(v, dict) else {}


def message_text(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for p in content:
            if isinstance(p, dict):
                if p.get("type") == "text":
                    parts.append(str(p.get("text", "")))
                elif p.get("type") in ("image_url", "input_image"):
                    parts.append("[image]" + " " * 3000)  # images are expensive: count ~750 tokens
            elif isinstance(p, str):
                parts.append(p)
        return "\n".join(parts)
    return str(content)


def request_text(messages: Iterable[Mapping[str, Any]]) -> str:
    out = []
    for m in messages or []:
        out.append(message_text(m.get("content")))
        for tc in m.get("tool_calls") or []:
            out.append(str((tc.get("function") or {}).get("arguments", "")))
    return "\n".join(out)


def estimate_tokens(text: str) -> int:
    """About four characters per token for English and code."""
    return max(1, math.ceil(len(text) / 4)) if text else 0


def extract(body: Mapping[str, Any], headers: Optional[Mapping[str, str]] = None, routing: Optional[Routing] = None) -> Dict[str, float]:
    routing = routing or Routing()
    headers = {k.lower(): v for k, v in (headers or {}).items()}
    messages = body.get("messages") or []
    text = request_text(messages)
    tokens = estimate_tokens(text)

    length = min(1.0, math.sqrt(tokens / 8000)) if tokens else 0.0

    n_tools = len(body.get("tools") or body.get("functions") or [])
    tool_turns = sum(1 for m in messages if m.get("role") in ("tool", "function"))
    tools = 0.0 if not (n_tools or tool_turns) else min(1.0, 0.35 + 0.2 * n_tools + 0.1 * tool_turns)

    lines = text.splitlines()
    code_lines = sum(1 for ln in lines if _CODE_LINE.match(ln))
    fences = text.count("```") // 2
    code = min(1.0, code_lines / 40 + 0.25 * fences)

    reasoning = min(1.0, len(set(m.lower() for m in _REASONING.findall(text))) / 2)

    tier_name = (
        headers.get(routing.tier_header)
        or str(_dict(body.get("metadata")).get("tier", "") or "")
        or str(_dict(body.get("sprintzero")).get("tier", "") or "")
    ).strip().lower()
    tier = float(routing.customer_tiers.get(tier_name, 0.0)) if tier_name else 0.0

    turns = min(1.0, sum(1 for m in messages if m.get("role") in ("user", "assistant")) / 12)

    return {
        "length": round(length, 4),
        "tools": round(tools, 4),
        "code": round(code, 4),
        "reasoning": round(reasoning, 4),
        "tier": round(tier, 4),
        "turns": round(turns, 4),
        "_tokens": tokens,
    }
