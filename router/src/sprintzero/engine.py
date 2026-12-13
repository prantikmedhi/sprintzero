"""The router: decide a tier, call it (direct, cascade or shadow), price the call, write the trace."""

from __future__ import annotations

import asyncio
import contextlib
import difflib
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Dict, List, Mapping, Optional, Set, Tuple

from . import quality
from .config import Config, Price, Target, Tier
from .features import estimate_tokens, extract, request_text
from .providers import RETRYABLE, Completion, Upstream
from .scorer import pick, score
from .store import Store

log = logging.getLogger("sprintzero")

AUTO = {"auto", "sprintzero", "sprintzero/auto", "router", ""}


@dataclass
class Decision:
    tier: Tier
    index: int  # -1 when the tier is not one of the configured tiers (a named model)
    score: float
    features: Dict[str, float]
    reason: str  # auto | pinned | forced | named | single
    request_model: str
    priced: bool = True


@dataclass
class JSONOut:
    status: int
    payload: Dict[str, Any]
    headers: Dict[str, str] = field(default_factory=dict)


@dataclass
class StreamOut:
    body: AsyncIterator[bytes]
    headers: Dict[str, str] = field(default_factory=dict)


def usage_of(payload: Mapping[str, Any]) -> Tuple[Optional[int], Optional[int]]:
    u = payload.get("usage") or {}
    pt, ct = u.get("prompt_tokens"), u.get("completion_tokens")
    return (int(pt) if pt is not None else None, int(ct) if ct is not None else None)


def similarity(a: str, b: str) -> float:
    a, b = (a or "")[:4000], (b or "")[:4000]
    if not a and not b:
        return 1.0
    return round(difflib.SequenceMatcher(None, a, b).ratio(), 4)


class Engine:
    def __init__(self, cfg: Config, store: Store, upstream: Optional[Upstream] = None):
        self.cfg = cfg
        self.store = store
        self.up = upstream or Upstream(cfg)
        self._bg: Set[asyncio.Task] = set()

    async def aclose(self) -> None:
        if self._bg:
            await asyncio.gather(*self._bg, return_exceptions=True)
        await self.up.aclose()

    # ── decision ────────────────────────────────────────────────────────
    def _resolve(self, name: str) -> Tuple[Tier, int, bool]:
        """Tier name, tier model, or provider/model -> (tier, index, priced)."""
        t = self.cfg.tier(name)
        if t:
            return t, self.cfg.tier_index(t.name), True
        t = self.cfg.tier_for_model(name)
        if t:
            return Tier(t.name, name, t.provider if t.model == name else next(f.provider for f in t.fallbacks if f.model == name), t.price), self.cfg.tier_index(t.name), True
        if "/" in name and name.split("/", 1)[0] in self.cfg.providers:
            prov, model = name.split("/", 1)
            return Tier("direct", model, prov, Price()), -1, False
        return Tier("direct", name, self.cfg.top.provider, Price()), -1, False

    def decide(self, body: Mapping[str, Any], headers: Mapping[str, str]) -> Decision:
        h = {k.lower(): v for k, v in headers.items()}
        feats = extract(body, h, self.cfg.routing)
        s = score(feats, self.cfg.routing.weights)
        requested = str(body.get("model") or "auto")
        forced = body.get("force_model") or (body.get("sprintzero") if isinstance(body.get("sprintzero"), dict) else {}).get("force_model") or h.get("x-sprintzero-force")
        if forced:
            tier, idx, priced = self._resolve(str(forced))
            return Decision(tier, idx, s, feats, "forced", requested, priced)
        if requested.lower() not in AUTO and not self.cfg.tier(requested):
            tier, idx, priced = self._resolve(requested)
            return Decision(tier, idx, s, feats, "named", requested, priced)
        if self.cfg.tier(requested):
            return Decision(self.cfg.tier(requested), self.cfg.tier_index(requested), s, feats, "forced", requested)
        pin = self.store.pinned()
        if pin and self.cfg.tier(pin):
            return Decision(self.cfg.tier(pin), self.cfg.tier_index(pin), s, feats, "pinned", requested)
        if len(self.cfg.tiers) == 1:
            return Decision(self.cfg.tiers[0], 0, s, feats, "single", requested)
        idx = pick(s, self.cfg.routing.thresholds)
        return Decision(self.cfg.tiers[idx], idx, s, feats, "auto", requested)

    # ── pricing ─────────────────────────────────────────────────────────
    def _tokens(self, payload: Mapping[str, Any], d: Decision, text: str = "") -> Tuple[int, int, bool]:
        pt, ct = usage_of(payload)
        estimated = pt is None or ct is None
        if pt is None:
            pt = int(d.features.get("_tokens", 0))
        if ct is None:
            ct = estimate_tokens(text or quality.answer_text(payload))
        return pt, ct, estimated

    def _price(self, tier: Tier, priced: bool, pt: int, ct: int) -> Tuple[Optional[float], Optional[float]]:
        if not priced:
            return None, None
        return round(tier.price.cost(pt, ct), 8), round(self.cfg.top.price.cost(pt, ct), 8)

    # ── main entry ──────────────────────────────────────────────────────
    async def chat(self, body: Dict[str, Any], headers: Mapping[str, str]) -> JSONOut | StreamOut:
        t0 = time.perf_counter()
        msgs = body.get("messages")
        if not isinstance(msgs, list) or not msgs or not all(isinstance(m, dict) for m in msgs):
            return JSONOut(400, {"error": {"message": "'messages' must be a non-empty list of message objects", "type": "invalid_request_error"}})
        d = self.decide(body, headers)
        routing_ms = round((time.perf_counter() - t0) * 1000, 3)
        h = {k.lower(): v for k, v in headers.items()}
        auth = h.get("authorization")
        top = self.cfg.top
        top_idx = len(self.cfg.tiers) - 1
        shadow = self.cfg.shadow and d.reason == "auto" and d.index < top_idx
        cascade = self.cfg.routing.mode == "cascade" and d.reason == "auto" and not shadow and d.index < top_idx
        serve = top if shadow else d.tier
        stream = bool(body.get("stream"))
        trace: Dict[str, Any] = {
            "id": "sz-" + uuid.uuid4().hex[:20],
            "ts": time.time(),
            "request_model": d.request_model,
            "decision": "shadow" if shadow else d.reason,
            "tier": serve.name,
            "model": serve.model,
            "provider": serve.provider,
            "score": d.score,
            "features": {k: v for k, v in d.features.items() if not k.startswith("_")},
            "stream": stream,
            "routing_ms": routing_ms,
        }
        info = {"x-sprintzero-tier": serve.name, "x-sprintzero-score": f"{d.score:.4f}", "x-sprintzero-decision": trace["decision"], "x-sprintzero-trace": trace["id"]}

        extra_cost = 0.0
        if cascade:
            first = await self.up.complete(serve, {**body, "stream": False}, auth)
            ok, why = (first.ok, None if first.ok else f"upstream {first.status}")
            if ok:
                ok, why = quality.check(first.payload, body, self.cfg.cascade.check_refusals)
            if ok and self.cfg.cascade.judge:
                ok, why, jcost = await self._judge(body, first.payload, auth)
                extra_cost += jcost
            if ok:
                if stream:
                    return self._synthetic_stream(first, d, serve, trace, info, body, t0, extra_cost)
                return self._finish_json(first, d, serve, trace, info, t0, extra_cost)
            if first.ok:
                pt, ct, _ = self._tokens(first.payload, d)
                extra_cost += serve.price.cost(pt, ct)
            log.info("cascade escalation (%s) %s -> %s", why, serve.name, top.name)
            trace.update(escalated=True, escalation_reason=why, tier=top.name, model=top.model, provider=top.provider)
            info.update({"x-sprintzero-tier": top.name, "x-sprintzero-escalated": why or "yes"})
            serve = top

        if stream:
            return await self._relay(d, serve, body, auth, trace, info, t0, extra_cost, shadow)
        res = await self.up.complete(serve, body, auth)
        out = self._finish_json(res, d, serve, trace, info, t0, extra_cost)
        if shadow and res.ok:
            self._spawn(self._shadow(d, body, auth, trace, quality.answer_text(res.payload)))
        return out

    # ── non-streaming ───────────────────────────────────────────────────
    def _finish_json(self, res: Completion, d: Decision, tier: Tier, trace: Dict[str, Any], info: Dict[str, str], t0: float, extra_cost: float) -> JSONOut:
        payload = dict(res.payload)
        trace.update(provider=res.provider, model=payload.get("model") or res.model, status=res.status, latency_ms=round((time.perf_counter() - t0) * 1000, 2))
        if res.ok:
            pt, ct, est = self._tokens(payload, d)
            cost, base = self._price(tier, d.priced, pt, ct)
            if cost is not None:
                cost = round(cost + extra_cost, 8)
            trace.update(prompt_tokens=pt, completion_tokens=ct, cost_usd=cost, baseline_cost_usd=base)
            usage = dict(payload.get("usage") or {"prompt_tokens": pt, "completion_tokens": ct, "total_tokens": pt + ct})
            usage["cost_usd"] = cost
            usage["baseline_cost_usd"] = base
            if est:
                usage["estimated"] = True
            payload["usage"] = usage
            payload["sprintzero"] = self._meta(d, tier, trace)
        else:
            trace["error"] = json.dumps(payload)[:1000]
        self._record(trace)
        return JSONOut(res.status, payload, info)

    def _meta(self, d: Decision, tier: Tier, trace: Mapping[str, Any]) -> Dict[str, Any]:
        return {
            "trace_id": trace["id"],
            "tier": tier.name,
            "decision": trace["decision"],
            "score": d.score,
            "escalated": bool(trace.get("escalated")),
            "escalation_reason": trace.get("escalation_reason"),
            "routing_ms": trace["routing_ms"],
            "provider": trace.get("provider"),
        }

    # ── streaming ───────────────────────────────────────────────────────
    async def _relay(self, d: Decision, tier: Tier, body: Dict[str, Any], auth: Optional[str], trace: Dict[str, Any], info: Dict[str, str], t0: float, extra_cost: float, shadow: bool) -> JSONOut | StreamOut:
        s = await self.up.stream(tier, body, auth)
        trace.update(provider=s.provider, model=s.model, status=s.status)
        if s.lines is None:
            trace.update(error=json.dumps(s.error_payload)[:1000], latency_ms=round((time.perf_counter() - t0) * 1000, 2))
            self._record(trace)
            return JSONOut(s.status, s.error_payload or {}, info)
        want_usage = bool((body.get("stream_options") or {}).get("include_usage"))

        async def gen() -> AsyncIterator[bytes]:
            text: List[str] = []
            usage: Dict[str, Any] = {}
            model = s.model
            try:
                async for line in s.lines:
                    if not line.strip():
                        continue
                    if not line.startswith("data:"):
                        yield (line + "\n\n").encode()
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                    except ValueError:
                        yield (line + "\n\n").encode()
                        continue
                    model = chunk.get("model") or model
                    for ch in chunk.get("choices") or []:
                        c = (ch.get("delta") or {}).get("content")
                        if isinstance(c, str):
                            text.append(c)
                    if chunk.get("usage"):
                        usage = dict(chunk["usage"])
                        if not want_usage and not chunk.get("choices"):
                            continue
                        pt, ct = int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0)
                        cost, base = self._price(tier, d.priced, pt, ct)
                        chunk["usage"] = {**usage, "cost_usd": None if cost is None else round(cost + extra_cost, 8), "baseline_cost_usd": base}
                        chunk["sprintzero"] = self._meta(d, tier, trace)
                        yield ("data: " + json.dumps(chunk) + "\n\n").encode()
                        continue
                    yield (line + "\n\n").encode()
                yield b"data: [DONE]\n\n"
            finally:
                # release the upstream connection now (breaking on [DONE] or a client disconnect
                # would otherwise leave it open until garbage collection)
                with contextlib.suppress(Exception):
                    await s.lines.aclose()
                full = "".join(text)
                pt, ct, _ = self._tokens({"usage": usage} if usage else {}, d, full)
                cost, base = self._price(tier, d.priced, pt, ct)
                trace.update(model=model, prompt_tokens=pt, completion_tokens=ct,
                             cost_usd=None if cost is None else round(cost + extra_cost, 8), baseline_cost_usd=base,
                             latency_ms=round((time.perf_counter() - t0) * 1000, 2))
                self._record(trace)
                if shadow:
                    self._spawn(self._shadow(d, body, auth, trace, full))

        return StreamOut(gen(), info)

    def _synthetic_stream(self, res: Completion, d: Decision, tier: Tier, trace: Dict[str, Any], info: Dict[str, str], body: Mapping[str, Any], t0: float, extra_cost: float) -> StreamOut:
        """Cascade answers are checked before anyone sees them, then replayed as a stream."""
        out = self._finish_json(res, d, tier, trace, info, t0, extra_cost)
        p = out.payload
        want_usage = bool((body.get("stream_options") or {}).get("include_usage"))
        base = {"id": p.get("id", trace["id"]), "object": "chat.completion.chunk", "created": p.get("created", int(time.time())), "model": p.get("model", tier.model)}
        choice = (p.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        text = quality.answer_text(p)

        async def gen() -> AsyncIterator[bytes]:
            def ev(obj: Dict[str, Any]) -> bytes:
                return ("data: " + json.dumps({**base, **obj}) + "\n\n").encode()

            yield ev({"choices": [{"index": 0, "delta": {"role": "assistant", "content": ""}, "finish_reason": None}]})
            step = 24
            for i in range(0, len(text), step):
                yield ev({"choices": [{"index": 0, "delta": {"content": text[i:i + step]}, "finish_reason": None}]})
                await asyncio.sleep(0)
            for i, tc in enumerate(msg.get("tool_calls") or []):
                yield ev({"choices": [{"index": 0, "delta": {"tool_calls": [{"index": i, "id": tc.get("id"), "type": "function", "function": tc.get("function")}]}, "finish_reason": None}]})
            yield ev({"choices": [{"index": 0, "delta": {}, "finish_reason": choice.get("finish_reason", "stop")}]})
            if want_usage:
                yield ev({"choices": [], "usage": p.get("usage"), "sprintzero": p.get("sprintzero")})
            yield b"data: [DONE]\n\n"

        return StreamOut(gen(), info)

    # ── cascade judge, shadow ───────────────────────────────────────────
    async def _judge(self, body: Mapping[str, Any], payload: Mapping[str, Any], auth: Optional[str]) -> Tuple[bool, Optional[str], float]:
        jt = self.cfg.tier(self.cfg.cascade.judge or "")
        if not jt:
            return True, None, 0.0
        req = {"messages": quality.judge_messages(body, quality.answer_text(payload)), "temperature": 0, "max_tokens": 4}
        r = await self.up.complete(jt, req, auth)
        if not r.ok:
            return True, None, 0.0
        pt, ct = usage_of(r.payload)
        cost = jt.price.cost(pt or 0, ct or 0)
        grade = quality.parse_grade(quality.answer_text(r.payload))
        if grade is not None and grade < self.cfg.cascade.judge_bar:
            return False, f"judge graded {grade}/10", cost
        return True, None, cost

    async def _shadow(self, d: Decision, body: Dict[str, Any], auth: Optional[str], trace: Dict[str, Any], served_text: str) -> None:
        try:
            r = await self.up.complete(d.tier, {**body, "stream": False}, auth)
            if not r.ok:
                trace.update(shadow_tier=d.tier.name, shadow_model=d.tier.model)
            else:
                pt, ct, _ = self._tokens(r.payload, d)
                trace.update(
                    shadow_tier=d.tier.name, shadow_model=r.payload.get("model") or d.tier.model,
                    shadow_similarity=similarity(served_text, quality.answer_text(r.payload)),
                    shadow_cost_usd=round(d.tier.price.cost(pt, ct), 8),
                )
            self._record(trace)
        except Exception as e:  # never let shadow traffic hurt the request path
            log.warning("shadow call failed: %s", e)

    # ── plumbing ────────────────────────────────────────────────────────
    def _spawn(self, coro: Any) -> None:
        task = asyncio.create_task(coro)
        self._bg.add(task)
        task.add_done_callback(self._bg.discard)

    def _record(self, trace: Dict[str, Any]) -> None:
        try:
            self.store.record(trace)
        except Exception as e:  # tracing must not break serving
            log.error("could not write trace: %s", e)
        log.info(
            "%s %s tier=%s model=%s score=%.3f%s status=%s cost=%s",
            trace["id"], trace["decision"], trace["tier"], trace.get("model"), trace["score"],
            " escalated" if trace.get("escalated") else "", trace.get("status"), trace.get("cost_usd"),
        )

    def models(self) -> List[Dict[str, Any]]:
        now = int(time.time())
        out = [{"id": "auto", "object": "model", "created": now, "owned_by": "sprintzero"}]
        for t in self.cfg.tiers:
            out.append({"id": t.name, "object": "model", "created": now, "owned_by": "sprintzero", "model": t.model})
        return out
