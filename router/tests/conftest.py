"""Shared fixtures: a programmable fake OpenAI-compatible upstream (httpx.MockTransport) and configs."""

from __future__ import annotations

import json
import time
from typing import Any, Callable, Dict, List, Optional

import httpx
import pytest

from sprintzero import config as config_mod
from sprintzero.engine import Engine
from sprintzero.providers import Upstream
from sprintzero.store import Store

EASY = [{"role": "user", "content": "hi"}]
HARD_TEXT = (
    "Debug and refactor this algorithm step by step, analyze the trade-offs and complexity:\n"
    "```python\ndef f(x):\n    return x\n```"
)
HARD = [{"role": "user", "content": HARD_TEXT}]
TOOLS = [{"type": "function", "function": {"name": "lookup", "parameters": {"type": "object", "properties": {}}}}]

SMALL_PRICE = {"input": 1.0, "output": 2.0}
FRONTIER_PRICE = {"input": 10.0, "output": 20.0}
MID_PRICE = {"input": 4.0, "output": 8.0}


def completion(model: str, content: Optional[str] = "ok", finish: str = "stop", usage: Optional[Dict[str, int]] = None, tool_calls: Optional[list] = None) -> Dict[str, Any]:
    msg: Dict[str, Any] = {"role": "assistant", "content": content}
    if tool_calls:
        msg["tool_calls"] = tool_calls
    out = {
        "id": "chatcmpl-fake",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [{"index": 0, "message": msg, "finish_reason": finish}],
    }
    if usage is not False:
        out["usage"] = usage or {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150}
    return out


def sse(model: str, text: str, include_usage: bool, usage: Optional[Dict[str, int]] = None) -> bytes:
    def ev(obj):
        return "data: " + json.dumps(obj) + "\n\n"

    base = {"id": "chatcmpl-fake", "object": "chat.completion.chunk", "created": 1, "model": model}
    out = ev({**base, "choices": [{"index": 0, "delta": {"role": "assistant", "content": ""}, "finish_reason": None}]})
    for i in range(0, len(text), 5):
        out += ev({**base, "choices": [{"index": 0, "delta": {"content": text[i:i + 5]}, "finish_reason": None}]})
    out += ev({**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
    if include_usage:
        out += ev({**base, "choices": [], "usage": usage or {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150}})
    out += "data: [DONE]\n\n"
    return out.encode()


class FakeUpstream:
    """Records every upstream call. `rules[model]` is a list of behaviours consumed in order (the last one
    repeats) or a callable(body, request) -> httpx.Response. Behaviours: an int status, "connect" (raises
    httpx.ConnectError), a dict payload (200), or an httpx.Response."""

    def __init__(self) -> None:
        self.calls: List[Dict[str, Any]] = []
        self.rules: Dict[str, Any] = {}
        self.closed_streams = 0

    def on(self, model: str, *behaviours: Any) -> "FakeUpstream":
        self.rules[model] = list(behaviours)
        return self

    def models_called(self) -> List[str]:
        return [c["body"]["model"] for c in self.calls]

    def default(self, body: Dict[str, Any]) -> httpx.Response:
        model = body["model"]
        text = f"answer from {model}"
        if body.get("stream"):
            want = bool((body.get("stream_options") or {}).get("include_usage"))
            return httpx.Response(200, content=sse(model + "-0613", text, want), headers={"content-type": "text/event-stream"})
        return httpx.Response(200, json=completion(model + "-0613", text))

    def handler(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        self.calls.append({"url": str(request.url), "headers": dict(request.headers), "body": body})
        rule = self.rules.get(body["model"])
        if callable(rule):
            return rule(body, request)
        if not rule:
            return self.default(body)
        b = rule.pop(0) if len(rule) > 1 else rule[0]
        if b == "connect":
            raise httpx.ConnectError("connection refused", request=request)
        if b == "ok":
            return self.default(body)
        if isinstance(b, int):
            return httpx.Response(b, json={"error": {"message": f"fake {b}", "type": "fake", "code": b}})
        if isinstance(b, httpx.Response):
            return b
        if isinstance(b, dict):
            return httpx.Response(200, json=b)
        raise AssertionError(f"bad behaviour {b!r}")

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.MockTransport(self.handler))


def raw_config(**over: Any) -> Dict[str, Any]:
    raw: Dict[str, Any] = {
        "providers": {
            "p1": {"base_url": "http://up1.test/v1", "api_key": ""},
            "p2": {"base_url": "http://up2.test/v1/", "api_key": "sk-provider-2"},
        },
        "tiers": [
            {"name": "small", "model": "small-m", "provider": "p1", "price": SMALL_PRICE},
            {"name": "frontier", "model": "big-m", "provider": "p1", "price": FRONTIER_PRICE,
             "fallbacks": [{"provider": "p2", "model": "big-backup"}]},
        ],
        "routing": {"mode": "direct", "thresholds": [0.2]},
    }
    for k, v in over.items():
        raw[k] = v
    return raw


@pytest.fixture
def fake() -> FakeUpstream:
    return FakeUpstream()


@pytest.fixture
def make_engine(tmp_path, fake):
    """make_engine(**raw_overrides, shadow=..., mode=...) -> Engine wired to the fake upstream."""
    engines: List[Engine] = []

    def _make(raw: Optional[Dict[str, Any]] = None, **over: Any) -> Engine:
        r = raw or raw_config()
        mode = over.pop("mode", None)
        if mode:
            r.setdefault("routing", {})["mode"] = mode
        for k, v in over.items():
            r[k] = v
        r.setdefault("storage", {"path": str(tmp_path / "traces.db")})
        cfg = config_mod.from_dict(r)
        store = Store(cfg.db_path)
        e = Engine(cfg, store, Upstream(cfg, fake.client()))
        engines.append(e)
        return e

    yield _make
    for e in engines:
        e.store.close()


async def collect(stream_out) -> str:
    chunks = []
    async for b in stream_out.body:
        chunks.append(b.decode())
    return "".join(chunks)


def parse_sse(raw: str) -> List[Any]:
    """Data payloads of an SSE body; '[DONE]' kept as the string."""
    out = []
    for block in raw.split("\n\n"):
        block = block.strip()
        if not block.startswith("data:"):
            continue
        data = block[5:].strip()
        out.append(data if data == "[DONE]" else json.loads(data))
    return out


def sse_text(events: List[Any]) -> str:
    return "".join(
        (ch.get("delta") or {}).get("content") or ""
        for e in events if isinstance(e, dict) for ch in e.get("choices") or []
    )


def pytest_configure(config):
    config.addinivalue_line("markers", "e2e: end-to-end test with real sockets, subprocesses and the openai client")
