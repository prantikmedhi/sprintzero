"""HTTP surface via Starlette's TestClient, with the fake upstream injected."""

import pytest
from starlette.testclient import TestClient

from sprintzero import __version__
from sprintzero.config import from_dict
from sprintzero.providers import Upstream
from sprintzero.server import create_app
from sprintzero.store import Store

from conftest import EASY, HARD, TOOLS, parse_sse, raw_config, sse_text


@pytest.fixture
def make_client(tmp_path, fake):
    clients = []

    def _make(**over):
        raw = raw_config(storage={"path": str(tmp_path / "srv.db")}, **over)
        cfg = from_dict(raw)
        app = create_app(cfg, Store(cfg.db_path), Upstream(cfg, fake.client()))
        c = TestClient(app)
        c.__enter__()
        clients.append(c)
        return c

    yield _make
    for c in clients:
        c.__exit__(None, None, None)


def test_chat_completions(make_client, fake):
    c = make_client()
    r = c.post("/v1/chat/completions", json={"model": "auto", "messages": EASY})
    assert r.status_code == 200
    assert r.headers["x-sprintzero-tier"] == "small"
    data = r.json()
    assert data["model"] == "small-m-0613"
    assert data["usage"]["cost_usd"] > 0 and "sprintzero" in data
    # the bare path works too
    r = c.post("/chat/completions", json={"model": "auto", "messages": HARD, "tools": TOOLS})
    assert r.json()["model"] == "big-m-0613"


def test_chat_stream(make_client, fake):
    c = make_client()
    with c.stream("POST", "/v1/chat/completions", json={"model": "auto", "stream": True, "messages": EASY}) as r:
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("text/event-stream")
        assert r.headers["cache-control"] == "no-cache"
        raw = "".join(r.iter_text())
    events = parse_sse(raw)
    assert sse_text(events) == "answer from small-m" and events[-1] == "[DONE]"
    r = c.get("/v1/sprintzero/traces")
    assert r.json()["data"][0]["stream"] == 1


def test_bad_json(make_client):
    c = make_client()
    r = c.post("/v1/chat/completions", content=b"{nope", headers={"content-type": "application/json"})
    assert r.status_code == 400 and "JSON" in r.json()["error"]["message"]
    r = c.post("/v1/chat/completions", json=[1, 2])
    assert r.status_code == 400
    r = c.post("/v1/chat/completions", json={"model": "auto"})
    assert r.status_code == 400 and "messages" in r.json()["error"]["message"]


def test_models_and_health(make_client):
    c = make_client()
    r = c.get("/v1/models")
    assert r.status_code == 200
    assert [m["id"] for m in r.json()["data"]] == ["auto", "small", "frontier"]
    h = c.get("/healthz").json()
    assert h == {"ok": True, "version": __version__, "pinned": None, "tiers": ["small", "frontier"]}


def test_stats_and_traces(make_client, fake):
    c = make_client()
    for _ in range(3):
        c.post("/v1/chat/completions", json={"model": "auto", "messages": EASY})
    st = c.get("/v1/sprintzero/stats").json()
    assert st["requests"] == 3 and st["by_tier"]["small"]["requests"] == 3
    assert st["saved_usd"] > 0
    assert c.get("/v1/sprintzero/stats", params={"since": "9999999999"}).json()["requests"] == 0
    tr = c.get("/v1/sprintzero/traces", params={"n": 2}).json()["data"]
    assert len(tr) == 2 and tr[0]["tier"] == "small"
    assert c.get("/v1/sprintzero/traces", params={"n": "lots"}).status_code == 400
    assert c.get("/v1/sprintzero/stats", params={"since": "yesterday"}).status_code == 400


def test_pin_unpin_local(make_client, fake):
    c = make_client()
    r = c.post("/v1/sprintzero/pin", json={"tier": "frontier"})
    assert r.status_code == 200 and r.json() == {"pinned": "frontier"}
    assert c.get("/healthz").json()["pinned"] == "frontier"
    data = c.post("/v1/chat/completions", json={"model": "auto", "messages": EASY}).json()
    assert data["sprintzero"]["decision"] == "pinned" and data["model"] == "big-m-0613"
    assert c.post("/v1/sprintzero/pin", json={"tier": "ghost"}).status_code == 400
    assert c.post("/v1/sprintzero/pin", content=b"junk").status_code == 400
    assert c.post("/v1/sprintzero/pin", json=["frontier"]).status_code == 400
    r = c.post("/v1/sprintzero/unpin")
    assert r.json() == {"pinned": None}
    data = c.post("/v1/chat/completions", json={"model": "auto", "messages": EASY}).json()
    assert data["sprintzero"]["decision"] == "auto"


def test_admin_token_required(make_client):
    c = make_client(server={"admin_token": "adm"})
    assert c.post("/v1/sprintzero/pin", json={"tier": "small"}).status_code == 403
    assert c.post("/v1/sprintzero/pin", json={"tier": "small"}, headers={"authorization": "Bearer wrong"}).status_code == 403
    assert c.post("/v1/sprintzero/pin", json={"tier": "small"}, headers={"authorization": "Bearer adm"}).status_code == 200
    assert c.post("/v1/sprintzero/unpin").status_code == 403
    assert c.post("/v1/sprintzero/unpin", headers={"x-sprintzero-admin": "adm"}).status_code == 200
    # a non-ASCII token is rejected, not a server error
    assert c.post("/v1/sprintzero/unpin", headers={"authorization": "Bearer déjà".encode("utf-8")}).status_code == 403


def test_api_keys_enforced(make_client, fake):
    c = make_client(server={"api_keys": ["sk-client"], "admin_token": "adm"})
    body = {"model": "auto", "messages": EASY}
    assert c.post("/v1/chat/completions", json=body).status_code == 401
    assert c.post("/v1/chat/completions", json=body, headers={"authorization": "Bearer nope"}).status_code == 401
    assert c.get("/v1/models").status_code == 401
    assert c.get("/v1/sprintzero/stats").status_code == 401
    assert c.get("/v1/sprintzero/traces").status_code == 401
    assert c.get("/").status_code == 401
    assert fake.calls == []
    ok = {"authorization": "Bearer sk-client"}
    assert c.post("/v1/chat/completions", json=body, headers=ok).status_code == 200
    assert c.get("/v1/models", headers=ok).status_code == 200
    assert c.get("/v1/sprintzero/stats", headers=ok).status_code == 200
    assert c.get("/v1/sprintzero/stats", headers={"authorization": "Bearer adm"}).status_code == 200
    assert c.get("/", headers=ok).status_code == 200
    assert c.get("/healthz").status_code == 200  # health stays open


def test_dashboard(make_client, fake):
    c = make_client()
    r = c.get("/")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    assert "saved" in r.text and "No requests yet" in r.text
    c.post("/v1/chat/completions", json={"model": "auto", "messages": EASY})
    c.post("/v1/chat/completions", json={"model": "auto", "messages": HARD, "tools": TOOLS})
    c.post("/v1/sprintzero/pin", json={"tier": "small"})
    r = c.get("/")
    assert "saved" in r.text and "small-m-0613" in r.text and "Pinned to small" in r.text
    assert "<script" not in r.text


def test_dashboard_escapes(make_client, fake):
    c = make_client()
    c.post("/v1/chat/completions", json={"model": "<script>x</script>", "messages": EASY})
    r = c.get("/")
    assert "<script>x" not in r.text


def test_malformed_fields_are_client_errors_not_500(make_client, fake):
    c = make_client()
    r = c.post("/v1/chat/completions", json={"model": "auto", "messages": ["hi"]})
    assert r.status_code == 400
    # odd but harmless metadata / sprintzero fields must not crash routing
    for extra in ({"metadata": "x"}, {"sprintzero": "x"}, {"metadata": None}):
        r = c.post("/v1/chat/completions", json={"model": "auto", "messages": EASY, **extra})
        assert r.status_code == 200, (extra, r.text)


def test_client_key_never_forwarded_upstream(make_client, fake):
    """With server.api_keys set and no provider key, the caller's SprintZero key must not reach the provider."""
    c = make_client(server={"api_keys": ["sk-client"]})  # provider p1 has no key of its own
    r = c.post("/v1/chat/completions", json={"model": "auto", "messages": EASY}, headers={"authorization": "Bearer sk-client"})
    assert r.status_code == 200
    assert all("sk-client" not in c_["headers"].get("authorization", "") for c_ in fake.calls)
