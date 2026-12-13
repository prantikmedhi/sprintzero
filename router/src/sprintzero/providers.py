"""Calls OpenAI-compatible upstreams, failing over across a tier's targets on 429, 5xx and network errors."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Dict, List, Optional

import httpx

from .config import Config, Provider, Target, Tier

log = logging.getLogger("sprintzero")

RETRYABLE = {408, 409, 425, 429, 500, 502, 503, 504, 520, 522, 524, 529}
STRIP_KEYS = ("force_model", "sprintzero")


@dataclass
class Attempt:
    provider: str
    model: str
    status: Optional[int]
    error: Optional[str] = None


@dataclass
class Completion:
    status: int
    payload: Dict[str, Any]
    provider: str
    model: str
    attempts: List[Attempt] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 300


@dataclass
class Stream:
    status: int
    provider: str
    model: str
    lines: Optional[AsyncIterator[str]] = None  # raw SSE lines when status is 2xx
    error_payload: Optional[Dict[str, Any]] = None
    attempts: List[Attempt] = field(default_factory=list)


def _error(status: int, message: str, kind: str = "upstream_error") -> Dict[str, Any]:
    return {"error": {"message": message, "type": kind, "code": status}}


def upstream_body(body: Dict[str, Any], model: str, stream: bool, provider: Provider) -> Dict[str, Any]:
    out = {k: v for k, v in body.items() if k not in STRIP_KEYS}
    out["model"] = model
    out["stream"] = stream
    if stream and provider.stream_usage:
        opts = dict(out.get("stream_options") or {})
        opts["include_usage"] = True
        out["stream_options"] = opts
    elif not stream:
        out.pop("stream_options", None)
    return out


class Upstream:
    def __init__(self, cfg: Config, client: Optional[httpx.AsyncClient] = None):
        self.cfg = cfg
        self.client = client or httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=10.0), follow_redirects=True)

    async def aclose(self) -> None:
        await self.client.aclose()

    def _request(self, target: Target, body: Dict[str, Any], stream: bool, auth: Optional[str]) -> httpx.Request:
        prov = self.cfg.providers[target.provider]
        headers = {"content-type": "application/json", "accept": "text/event-stream" if stream else "application/json"}
        headers.update(prov.headers)
        if prov.api_key:
            headers["authorization"] = f"Bearer {prov.api_key}"
        elif auth:
            headers["authorization"] = auth
        data = json.dumps(upstream_body(body, target.model, stream, prov)).encode()
        return self.client.build_request(
            "POST", f"{prov.base_url}/chat/completions", content=data, headers=headers,
            timeout=httpx.Timeout(prov.timeout, connect=10.0),
        )

    async def complete(self, tier: Tier, body: Dict[str, Any], auth: Optional[str] = None, targets: Optional[List[Target]] = None) -> Completion:
        attempts: List[Attempt] = []
        last: Optional[Completion] = None
        for t in targets or tier.targets():
            try:
                r = await self.client.send(self._request(t, body, False, auth))
            except httpx.HTTPError as e:
                attempts.append(Attempt(t.provider, t.model, None, f"{type(e).__name__}: {e}"))
                last = Completion(502, _error(502, f"{t.provider} unreachable: {type(e).__name__}"), t.provider, t.model)
                log.warning("upstream %s/%s failed: %s; trying next", t.provider, t.model, type(e).__name__)
                continue
            try:
                payload = r.json()
            except ValueError:
                payload = _error(r.status_code, r.text[:500] or "non-JSON response")
            attempts.append(Attempt(t.provider, t.model, r.status_code))
            last = Completion(r.status_code, payload, t.provider, t.model)
            if r.status_code in RETRYABLE:
                log.warning("upstream %s/%s returned %s; trying next", t.provider, t.model, r.status_code)
                continue
            break
        assert last is not None
        last.attempts = attempts
        return last

    async def stream(self, tier: Tier, body: Dict[str, Any], auth: Optional[str] = None) -> Stream:
        attempts: List[Attempt] = []
        last = Stream(502, tier.provider, tier.model, error_payload=_error(502, "no upstream available"))
        for t in tier.targets():
            try:
                r = await self.client.send(self._request(t, body, True, auth), stream=True)
            except httpx.HTTPError as e:
                attempts.append(Attempt(t.provider, t.model, None, f"{type(e).__name__}: {e}"))
                last = Stream(502, t.provider, t.model, error_payload=_error(502, f"{t.provider} unreachable: {type(e).__name__}"))
                continue
            attempts.append(Attempt(t.provider, t.model, r.status_code))
            if r.status_code >= 400:
                raw = await r.aread()
                await r.aclose()
                try:
                    payload = json.loads(raw)
                except ValueError:
                    payload = _error(r.status_code, raw.decode(errors="replace")[:500])
                last = Stream(r.status_code, t.provider, t.model, error_payload=payload)
                if r.status_code in RETRYABLE:
                    continue
                break

            async def lines(resp: httpx.Response = r) -> AsyncIterator[str]:
                try:
                    async for line in resp.aiter_lines():
                        yield line
                finally:
                    await resp.aclose()

            last = Stream(r.status_code, t.provider, t.model, lines=lines())
            break
        last.attempts = attempts
        return last
