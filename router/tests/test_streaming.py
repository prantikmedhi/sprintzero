"""Streaming: direct SSE relay (usage handling, tracing) and cascade's synthetic stream."""

import json

import httpx
import pytest

from sprintzero.engine import JSONOut, StreamOut

from conftest import EASY, HARD, TOOLS, collect, completion, parse_sse, sse, sse_text

SMALL_COST = (100 * 1.0 + 50 * 2.0) / 1e6
TOP_COST = (100 * 10.0 + 50 * 20.0) / 1e6


async def test_direct_stream_strips_usage_when_not_requested(make_engine, fake):
    e = make_engine()
    out = await e.chat({"model": "auto", "stream": True, "messages": EASY}, {})
    assert isinstance(out, StreamOut)
    assert out.headers["x-sprintzero-tier"] == "small"
    assert e.store.recent(1) == []  # trace is written when the stream ends
    raw = await collect(out)
    events = parse_sse(raw)
    assert events[-1] == "[DONE]"
    assert raw.count("[DONE]") == 1
    assert sse_text(events) == "answer from small-m"
    assert not any(isinstance(ev, dict) and ev.get("usage") for ev in events)
    # the router always asks the upstream for usage so it can price the call
    up = fake.calls[0]["body"]
    assert up["stream"] is True and up["stream_options"] == {"include_usage": True}
    row = e.store.recent(1)[0]
    assert row["stream"] == 1 and row["status"] == 200
    assert row["model"] == "small-m-0613"
    assert row["prompt_tokens"] == 100 and row["completion_tokens"] == 50
    assert row["cost_usd"] == pytest.approx(SMALL_COST)
    assert row["baseline_cost_usd"] == pytest.approx(TOP_COST)


async def test_direct_stream_keeps_usage_with_cost_when_requested(make_engine, fake):
    e = make_engine()
    out = await e.chat({"model": "auto", "stream": True, "stream_options": {"include_usage": True}, "messages": HARD, "tools": TOOLS}, {})
    events = parse_sse(await collect(out))
    usage_events = [ev for ev in events if isinstance(ev, dict) and ev.get("usage")]
    assert len(usage_events) == 1
    u = usage_events[0]
    assert u["choices"] == []
    assert u["usage"]["cost_usd"] == pytest.approx(TOP_COST)
    assert u["usage"]["baseline_cost_usd"] == pytest.approx(TOP_COST)
    assert u["sprintzero"]["tier"] == "frontier"
    assert sse_text(events) == "answer from big-m"
    assert e.store.recent(1)[0]["cost_usd"] == pytest.approx(TOP_COST)


async def test_stream_without_upstream_usage_estimates(make_engine, fake):
    raw_cfg = None
    e = make_engine(raw_cfg)
    fake.on("small-m", httpx.Response(200, content=sse("small-m", "12345678", include_usage=False), headers={"content-type": "text/event-stream"}))
    out = await e.chat({"model": "auto", "stream": True, "messages": EASY}, {})
    events = parse_sse(await collect(out))
    assert sse_text(events) == "12345678"
    row = e.store.recent(1)[0]
    assert row["completion_tokens"] == 2  # estimated from the text
    assert row["cost_usd"] > 0


async def test_stream_provider_without_stream_usage(make_engine, fake):
    from conftest import raw_config

    raw = raw_config()
    raw["providers"]["p1"]["stream_usage"] = False
    e = make_engine(raw)
    out = await e.chat({"model": "auto", "stream": True, "messages": EASY}, {})
    await collect(out)
    assert "stream_options" not in fake.calls[0]["body"]


async def test_stream_failover_and_error(make_engine, fake):
    e = make_engine()
    fake.on("big-m", 429)
    out = await e.chat({"model": "frontier", "stream": True, "messages": EASY}, {})
    assert isinstance(out, StreamOut)
    assert sse_text(parse_sse(await collect(out))) == "answer from big-backup"
    assert fake.models_called() == ["big-m", "big-backup"]

    fake.calls.clear()
    fake.on("big-m", httpx.Response(400, json={"error": {"message": "nope"}}))
    out = await e.chat({"model": "frontier", "stream": True, "messages": EASY}, {})
    assert isinstance(out, JSONOut) and out.status == 400
    assert out.payload == {"error": {"message": "nope"}}
    assert fake.models_called() == ["big-m"]
    assert e.store.recent(1)[0]["status"] == 400

    fake.on("big-m", "connect").on("big-backup", 503)
    out = await e.chat({"model": "frontier", "stream": True, "messages": EASY}, {})
    assert isinstance(out, JSONOut) and out.status == 503


class TrackedStream(httpx.AsyncByteStream):
    def __init__(self, data: bytes):
        self.data = data
        self.closed = False

    async def __aiter__(self):
        yield self.data

    async def aclose(self):
        self.closed = True


async def test_stream_closes_upstream_response(make_engine, fake):
    e = make_engine()
    body = sse("small-m", "hello", True) + b"data: {\"trailing\": true}\n\n"  # data after [DONE]
    tracked = TrackedStream(body)
    fake.on("small-m", httpx.Response(200, stream=tracked, headers={"content-type": "text/event-stream"}))
    out = await e.chat({"model": "auto", "stream": True, "messages": EASY}, {})
    await collect(out)
    assert tracked.closed, "upstream response must be released as soon as the relay finishes"


async def test_stream_client_disconnect_records_trace(make_engine, fake):
    e = make_engine()
    out = await e.chat({"model": "auto", "stream": True, "messages": EASY}, {})
    agen = out.body
    await agen.__anext__()
    await agen.aclose()  # client went away
    row = e.store.recent(1)[0]
    assert row["status"] == 200 and row["stream"] == 1


async def test_cascade_synthetic_stream(make_engine, fake):
    e = make_engine(mode="cascade")
    long = "The quick brown fox jumps over the lazy dog. " * 3
    fake.on("small-m", completion("small-m", long))
    out = await e.chat({"model": "auto", "stream": True, "messages": EASY}, {})
    assert isinstance(out, StreamOut)
    events = parse_sse(await collect(out))
    assert sse_text(events) == long
    assert len([ev for ev in events if isinstance(ev, dict)]) > 3
    assert events[-1] == "[DONE]"
    assert all(ev["object"] == "chat.completion.chunk" for ev in events if isinstance(ev, dict))
    assert not any(isinstance(ev, dict) and ev.get("usage") for ev in events)
    finals = [ev for ev in events if isinstance(ev, dict) and ev["choices"] and ev["choices"][0]["finish_reason"]]
    assert finals[-1]["choices"][0]["finish_reason"] == "stop"
    # upstream was called without streaming
    assert fake.calls[0]["body"]["stream"] is False
    row = e.store.recent(1)[0]
    assert row["tier"] == "small" and row["stream"] == 1


async def test_cascade_synthetic_stream_usage_and_tool_calls(make_engine, fake):
    e = make_engine(mode="cascade")
    tc = [{"id": "c1", "type": "function", "function": {"name": "lookup", "arguments": "{\"q\": 1}"}}]
    fake.on("small-m", completion("small-m", "", tool_calls=tc, finish="tool_calls"))
    out = await e.chat({"model": "auto", "stream": True, "stream_options": {"include_usage": True}, "messages": EASY}, {})
    events = [ev for ev in parse_sse(await collect(out)) if isinstance(ev, dict)]
    deltas = [ch["delta"] for ev in events for ch in ev["choices"]]
    assert any(d.get("tool_calls") and d["tool_calls"][0]["function"]["name"] == "lookup" for d in deltas)
    assert events[-1]["usage"]["cost_usd"] == pytest.approx(SMALL_COST)
    assert events[-1]["sprintzero"]["decision"] == "auto"


async def test_cascade_stream_escalation_relays_top(make_engine, fake):
    e = make_engine(mode="cascade")
    fake.on("small-m", completion("small-m", "I'm not able to answer that."))
    out = await e.chat({"model": "auto", "stream": True, "stream_options": {"include_usage": True}, "messages": EASY}, {})
    assert isinstance(out, StreamOut)
    assert out.headers["x-sprintzero-escalated"] == "refusal or uncertainty"
    events = parse_sse(await collect(out))
    assert sse_text(events) == "answer from big-m"
    usage = [ev for ev in events if isinstance(ev, dict) and ev.get("usage")][0]
    assert usage["usage"]["cost_usd"] == pytest.approx(SMALL_COST + TOP_COST)
    assert usage["sprintzero"]["escalated"] is True
    row = e.store.recent(1)[0]
    assert row["escalated"] == 1 and row["cost_usd"] == pytest.approx(SMALL_COST + TOP_COST)
    assert fake.calls[0]["body"]["stream"] is False and fake.calls[1]["body"]["stream"] is True


async def test_shadow_stream(make_engine, fake):
    e = make_engine(shadow=True)
    out = await e.chat({"model": "auto", "stream": True, "messages": EASY}, {})
    assert sse_text(parse_sse(await collect(out))) == "answer from big-m"
    await e.aclose()
    row = e.store.recent(1)[0]
    assert row["decision"] == "shadow" and row["shadow_similarity"] is not None


def test_sse_helper_roundtrip():
    events = parse_sse(sse("m", "abcdefghijk", True).decode())
    assert sse_text(events) == "abcdefghijk" and events[-1] == "[DONE]"
    assert json.dumps(events[-2]["usage"])
