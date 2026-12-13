"""Checks a cheap answer must pass in cascade mode before it reaches the caller."""

from __future__ import annotations

import json
import re
from typing import Any, Mapping, Optional, Tuple

_REFUSAL = re.compile(
    r"(\bI(?:['’]m| am) (?:not able|unable) to\b|\bI can(?:not|['’]t) (?:help|assist|answer|do that|provide|complete)\b|"
    r"\bas an AI(?: language model)?\b|\bI do(?: not|n['’]t) (?:know|have (?:enough|access))\b|"
    r"\bI(?:['’]m| am) not sure\b|\bbeyond my (?:capabilities|abilities)\b)",
    re.IGNORECASE,
)


def answer_text(resp: Mapping[str, Any]) -> str:
    try:
        msg = resp["choices"][0]["message"]
    except (KeyError, IndexError, TypeError):
        return ""
    content = msg.get("content")
    if isinstance(content, list):
        return "".join(p.get("text", "") for p in content if isinstance(p, dict))
    return content or ""


def check(resp: Mapping[str, Any], request: Mapping[str, Any], check_refusals: bool = True) -> Tuple[bool, Optional[str]]:
    """Return (passes, reason). Deterministic and free: no model call."""
    choices = resp.get("choices") or []
    if not choices:
        return False, "no choices"
    choice = choices[0]
    msg = choice.get("message") or {}
    text = answer_text(resp).strip()
    tool_calls = msg.get("tool_calls") or []

    if choice.get("finish_reason") == "content_filter":
        return False, "content filter"
    if choice.get("finish_reason") == "length" and not (request.get("max_tokens") or request.get("max_completion_tokens")):
        return False, "truncated"
    if not text and not tool_calls:
        return False, "empty answer"
    for tc in tool_calls:
        args = (tc.get("function") or {}).get("arguments") or "{}"
        try:
            json.loads(args)
        except ValueError:
            return False, "malformed tool arguments"
    rf = request.get("response_format") or {}
    if isinstance(rf, dict) and rf.get("type") in ("json_object", "json_schema") and text:
        try:
            json.loads(text)
        except ValueError:
            return False, "invalid JSON"
    if check_refusals and text and len(text) < 600 and _REFUSAL.search(text):
        return False, "refusal or uncertainty"
    return True, None


JUDGE_PROMPT = (
    "You grade answers. Reply with a single integer from 1 to 10: how completely and correctly the answer "
    "responds to the request. 10 = fully correct and complete. Reply with the number only."
)


def judge_messages(request: Mapping[str, Any], answer: str) -> list:
    convo = []
    for m in request.get("messages") or []:
        c = m.get("content")
        if isinstance(c, list):
            c = " ".join(p.get("text", "") for p in c if isinstance(p, dict))
        convo.append(f"{m.get('role', 'user')}: {c}")
    return [
        {"role": "system", "content": JUDGE_PROMPT},
        {"role": "user", "content": "REQUEST:\n" + "\n".join(convo)[-12000:] + "\n\nANSWER:\n" + answer[-8000:]},
    ]


def parse_grade(text: str) -> Optional[int]:
    m = re.search(r"\b(10|[1-9])\b", text or "")
    return int(m.group(1)) if m else None
