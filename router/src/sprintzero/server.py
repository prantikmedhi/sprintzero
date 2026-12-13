"""OpenAI-compatible HTTP server."""

from __future__ import annotations

import contextlib
import hmac
import json
import time
from typing import Optional

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, Response, StreamingResponse
from starlette.routing import Route

from . import __version__
from .config import Config
from .dashboard import render
from .engine import Engine, JSONOut
from .providers import Upstream
from .store import Store


def _err(status: int, message: str, kind: str = "invalid_request_error") -> JSONResponse:
    return JSONResponse({"error": {"message": message, "type": kind, "code": status}}, status_code=status)


def _token(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    return auth[7:].strip() if auth.lower().startswith("bearer ") else ""


def _same(a: str, b: str) -> bool:
    """Constant-time comparison that also accepts non-ASCII input (hmac rejects non-ASCII str)."""
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def create_app(cfg: Config, store: Optional[Store] = None, upstream: Optional[Upstream] = None) -> Starlette:
    store = store or Store(cfg.db_path)
    engine = Engine(cfg, store, upstream)

    def client_ok(request: Request) -> bool:
        if not cfg.server.api_keys:
            return True
        tok = _token(request)
        return any(_same(tok, k) for k in cfg.server.api_keys)

    def admin_ok(request: Request) -> bool:
        if cfg.server.admin_token:
            return _same(request.headers.get("x-sprintzero-admin", ""), cfg.server.admin_token) or _same(_token(request), cfg.server.admin_token)
        host = request.client.host if request.client else ""
        return host in ("127.0.0.1", "::1", "localhost", "testclient")

    async def chat(request: Request) -> Response:
        if not client_ok(request):
            return _err(401, "invalid SprintZero API key", "authentication_error")
        try:
            body = await request.json()
        except (ValueError, json.JSONDecodeError):
            return _err(400, "body must be JSON")
        if not isinstance(body, dict):
            return _err(400, "body must be a JSON object")
        headers = dict(request.headers)
        if cfg.server.api_keys:
            # The caller's bearer is a SprintZero key: never forward it to an upstream provider.
            headers.pop("authorization", None)
        out = await engine.chat(body, headers)
        if isinstance(out, JSONOut):
            return JSONResponse(out.payload, status_code=out.status, headers=out.headers)
        headers = {**out.headers, "cache-control": "no-cache", "x-accel-buffering": "no"}
        return StreamingResponse(out.body, media_type="text/event-stream", headers=headers)

    async def models(request: Request) -> Response:
        if not client_ok(request):
            return _err(401, "invalid SprintZero API key", "authentication_error")
        return JSONResponse({"object": "list", "data": engine.models()})

    async def health(_: Request) -> Response:
        return JSONResponse({"ok": True, "version": __version__, "pinned": store.pinned(0), "tiers": [t.name for t in cfg.tiers]})

    async def stats(request: Request) -> Response:
        if not client_ok(request) and not admin_ok(request):
            return _err(401, "unauthorised", "authentication_error")
        since = request.query_params.get("since")
        try:
            since_ts = float(since) if since else None
        except ValueError:
            return _err(400, "'since' must be a unix timestamp")
        return JSONResponse(store.stats(since_ts))

    async def traces(request: Request) -> Response:
        if not client_ok(request) and not admin_ok(request):
            return _err(401, "unauthorised", "authentication_error")
        try:
            n = max(1, min(500, int(request.query_params.get("n", "50"))))
        except ValueError:
            return _err(400, "'n' must be an integer")
        return JSONResponse({"data": store.recent(n)})

    async def pin(request: Request) -> Response:
        if not admin_ok(request):
            return _err(403, "admin token required", "permission_error")
        try:
            data = await request.json()
        except ValueError:
            data = None
        tier = data.get("tier") if isinstance(data, dict) else None
        if not tier or not cfg.tier(tier):
            return _err(400, f"tier must be one of {[t.name for t in cfg.tiers]}")
        store.set_state("pin", tier)
        return JSONResponse({"pinned": tier})

    async def unpin(request: Request) -> Response:
        if not admin_ok(request):
            return _err(403, "admin token required", "permission_error")
        store.set_state("pin", None)
        return JSONResponse({"pinned": None})

    async def dashboard(request: Request) -> Response:
        if cfg.server.api_keys and not admin_ok(request) and not client_ok(request):
            return HTMLResponse("<h1>401</h1>", status_code=401)
        return HTMLResponse(render(cfg, store.stats(), store.recent(40), store.pinned(0), __version__, time.time()))

    @contextlib.asynccontextmanager
    async def lifespan(app: Starlette):
        yield
        await engine.aclose()

    routes = [
        Route("/v1/chat/completions", chat, methods=["POST"]),
        Route("/chat/completions", chat, methods=["POST"]),
        Route("/v1/models", models, methods=["GET"]),
        Route("/healthz", health, methods=["GET"]),
        Route("/v1/sprintzero/stats", stats, methods=["GET"]),
        Route("/v1/sprintzero/traces", traces, methods=["GET"]),
        Route("/v1/sprintzero/pin", pin, methods=["POST"]),
        Route("/v1/sprintzero/unpin", unpin, methods=["POST"]),
        Route("/", dashboard, methods=["GET"]),
    ]
    app = Starlette(routes=routes, lifespan=lifespan)
    app.state.engine = engine
    app.state.store = store
    return app
