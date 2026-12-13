"""True end-to-end: a fake OpenAI-compatible upstream on a real port, `sprintzero serve` as subprocesses,
and the official `openai` client pointed at the router exactly as the docs show."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn
import yaml
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, StreamingResponse
from starlette.routing import Route

openai = pytest.importorskip("openai")

pytestmark = pytest.mark.e2e

SMALL, BIG = "fake-small-1", "fake-big-1"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


# ── fake upstream ───────────────────────────────────────────────────────

def make_upstream(seen: list) -> Starlette:
    async def chat(request: Request):
        body = await request.json()
        seen.append({"auth": request.headers.get("authorization"), "body": body})
        model = body["model"]
        prompt = " ".join(str(m.get("content")) for m in body["messages"])
        if "REFUSE" in prompt and model == SMALL:
            answer = "I'm sorry, but I can't help with that."
        else:
            answer = f"[{model}] You said: {prompt[:60]}"
        usage = {"prompt_tokens": len(prompt) // 4 + 1, "completion_tokens": len(answer) // 4 + 1}
        usage["total_tokens"] = usage["prompt_tokens"] + usage["completion_tokens"]
        base = {"id": "chatcmpl-e2e", "created": int(time.time()), "model": model + "-2026"}
        if not body.get("stream"):
            return JSONResponse({**base, "object": "chat.completion", "usage": usage,
                                 "choices": [{"index": 0, "message": {"role": "assistant", "content": answer}, "finish_reason": "stop"}]})
        want_usage = bool((body.get("stream_options") or {}).get("include_usage"))

        async def gen():
            def ev(obj):
                return ("data: " + json.dumps({**base, "object": "chat.completion.chunk", **obj}) + "\n\n").encode()

            yield ev({"choices": [{"index": 0, "delta": {"role": "assistant", "content": ""}, "finish_reason": None}]})
            for i in range(0, len(answer), 7):
                yield ev({"choices": [{"index": 0, "delta": {"content": answer[i:i + 7]}, "finish_reason": None}]})
            yield ev({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
            if want_usage:
                yield ev({"choices": [], "usage": usage})
            yield b"data: [DONE]\n\n"

        return StreamingResponse(gen(), media_type="text/event-stream")

    return Starlette(routes=[Route("/v1/chat/completions", chat, methods=["POST"])])


class ThreadServer:
    def __init__(self, app, port):
        self.server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error", lifespan="off"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def __enter__(self):
        self.thread.start()
        deadline = time.time() + 10
        while not self.server.started:
            assert time.time() < deadline, "fake upstream did not start"
            time.sleep(0.02)
        return self

    def __exit__(self, *exc):
        self.server.should_exit = True
        self.thread.join(5)


def start_router(conf: Path, port: int, env: dict, *extra: str) -> subprocess.Popen:
    proc = subprocess.Popen(
        [sys.executable, "-m", "sprintzero", "serve", "--config", str(conf), "--port", str(port), "--quiet", *extra],
        env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    deadline = time.time() + 20
    while True:
        if proc.poll() is not None:
            raise AssertionError("router exited early:\n" + proc.stdout.read().decode())
        try:
            if httpx.get(f"http://127.0.0.1:{port}/healthz", timeout=0.5).status_code == 200:
                return proc
        except httpx.HTTPError:
            pass
        assert time.time() < deadline, "router did not start"
        time.sleep(0.05)


def stop(proc: subprocess.Popen) -> str:
    proc.terminate()
    try:
        out, _ = proc.communicate(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        out, _ = proc.communicate()
    return out.decode(errors="replace")


@pytest.fixture(scope="module")
def stack(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("e2e")
    seen: list = []
    up_port, direct_port, cascade_port = free_port(), free_port(), free_port()
    db = tmp / "e2e.db"
    cascade_db = tmp / "cascade.db"
    raw = {
        "providers": {"fake": {"base_url": f"http://127.0.0.1:{up_port}/v1", "api_key": ""}},
        "tiers": [
            {"name": "small", "model": SMALL, "provider": "fake", "price": {"input": 0.15, "output": 0.60}},
            {"name": "frontier", "model": BIG, "provider": "fake", "price": {"input": 2.50, "output": 10.00}},
        ],
        "routing": {"mode": "direct", "thresholds": [0.2]},
        "storage": {"path": str(db)},
    }
    conf = tmp / "sprintzero.yaml"
    conf.write_text(yaml.safe_dump(raw))
    raw["storage"]["path"] = str(cascade_db)
    cconf = tmp / "cascade.yaml"
    cconf.write_text(yaml.safe_dump(raw))
    env = {**os.environ, "SPRINTZERO_HOME": str(tmp / "home"), "PYTHONUNBUFFERED": "1"}
    env.pop("SPRINTZERO_CONFIG", None)

    with ThreadServer(make_upstream(seen), up_port):
        direct = start_router(conf, direct_port, env)
        cascade = None
        try:
            cascade = start_router(cconf, cascade_port, env, "--mode", "cascade")
            yield {"seen": seen, "conf": conf, "db": db, "cascade_db": cascade_db, "env": env,
                   "direct": direct_port, "cascade": cascade_port, "procs": (direct, cascade)}
        finally:
            logs = [stop(p) for p in (direct, cascade) if p is not None]
            assert all("Traceback" not in log for log in logs), "\n".join(logs)


def client(port):
    return openai.OpenAI(base_url=f"http://127.0.0.1:{port}/v1", api_key="sk-test", max_retries=0, timeout=10)


def extra(usage):
    return getattr(usage, "model_extra", None) or {}


def test_openai_client_direct_routing(stack):
    c = client(stack["direct"])
    resp = c.chat.completions.create(model="auto", messages=[{"role": "user", "content": "What is 2+2?"}])
    assert resp.model == SMALL + "-2026"
    assert "What is 2+2?" in resp.choices[0].message.content
    cost = extra(resp.usage).get("cost_usd") if extra(resp.usage) else getattr(resp.usage, "cost_usd", None)
    assert cost is not None and cost > 0
    assert extra(resp.usage)["baseline_cost_usd"] > cost
    assert stack["seen"][-1]["auth"] == "Bearer sk-test"  # provider has no key: caller's key forwarded

    hard = ("Debug and refactor this algorithm step by step, analyze the trade-offs and complexity:\n"
            "```python\ndef f(x):\n    return x\n```")
    resp = c.chat.completions.create(model="auto", messages=[{"role": "user", "content": hard}])
    assert resp.model == BIG + "-2026"
    assert extra(resp.usage)["cost_usd"] == pytest.approx(extra(resp.usage)["baseline_cost_usd"])

    raw = c.chat.completions.with_raw_response.create(model="auto", messages=[{"role": "user", "content": "hi"}])
    assert raw.headers["x-sprintzero-tier"] == "small"
    assert raw.parse().model == SMALL + "-2026"


def test_openai_client_force_model(stack):
    c = client(stack["direct"])
    resp = c.chat.completions.create(model="auto", messages=[{"role": "user", "content": "hi"}], extra_body={"force_model": "frontier"})
    assert resp.model == BIG + "-2026"
    assert "force_model" not in stack["seen"][-1]["body"]
    resp = c.chat.completions.create(model="auto", messages=[{"role": "user", "content": "hi"}], extra_headers={"x-sprintzero-force": "frontier"})
    assert resp.model == BIG + "-2026"
    models = [m.id for m in c.models.list()]
    assert models == ["auto", "small", "frontier"]


def test_openai_client_streaming(stack):
    c = client(stack["direct"])
    stream = c.chat.completions.create(model="auto", messages=[{"role": "user", "content": "stream please"}], stream=True)
    chunks = list(stream)
    text = "".join(ch.choices[0].delta.content or "" for ch in chunks if ch.choices)
    assert text == f"[{SMALL}] You said: stream please"
    assert all(ch.usage is None for ch in chunks)  # usage chunk stripped: client did not ask

    stream = c.chat.completions.create(model="auto", messages=[{"role": "user", "content": "stream please"}], stream=True,
                                       stream_options={"include_usage": True})
    chunks = list(stream)
    with_usage = [ch for ch in chunks if ch.usage is not None]
    assert len(with_usage) == 1
    assert extra(with_usage[0].usage)["cost_usd"] > 0
    assert "".join(ch.choices[0].delta.content or "" for ch in chunks if ch.choices) == text


def test_openai_client_cascade(stack):
    c = client(stack["cascade"])
    ok = c.chat.completions.create(model="auto", messages=[{"role": "user", "content": "hello"}])
    assert ok.model == SMALL + "-2026"
    assert ok.model_extra["sprintzero"]["escalated"] is False

    esc = c.chat.completions.create(model="auto", messages=[{"role": "user", "content": "please REFUSE this"}])
    assert esc.model == BIG + "-2026"
    meta = esc.model_extra["sprintzero"]
    assert meta["escalated"] is True and meta["escalation_reason"] == "refusal or uncertainty"
    assert "can't help" not in esc.choices[0].message.content
    assert extra(esc.usage)["cost_usd"] > extra(esc.usage)["baseline_cost_usd"]  # paid for both calls

    stream = c.chat.completions.create(model="auto", messages=[{"role": "user", "content": "hello stream"}], stream=True)
    text = "".join(ch.choices[0].delta.content or "" for ch in stream if ch.choices)
    assert text == f"[{SMALL}] You said: hello stream"  # synthetic stream of the checked answer

    stream = c.chat.completions.create(model="auto", messages=[{"role": "user", "content": "REFUSE in a stream"}], stream=True)
    text = "".join(ch.choices[0].delta.content or "" for ch in stream if ch.choices)
    assert text.startswith(f"[{BIG}]")


def test_remote_pin_and_stats_cli(stack):
    env, port = stack["env"], stack["direct"]
    url = f"http://127.0.0.1:{port}"

    def cli(*args):
        return subprocess.run([sys.executable, "-m", "sprintzero", *args, "--config", str(stack["conf"])],
                              env=env, capture_output=True, text=True, timeout=30)

    r = cli("pin", "frontier", "--url", url)
    assert r.returncode == 0, r.stderr
    resp = client(port).chat.completions.create(model="auto", messages=[{"role": "user", "content": "hi"}])
    assert resp.model == BIG + "-2026" and resp.model_extra["sprintzero"]["decision"] == "pinned"
    assert cli("unpin", "--url", url).returncode == 0
    resp = client(port).chat.completions.create(model="auto", messages=[{"role": "user", "content": "hi"}])
    assert resp.model_extra["sprintzero"]["decision"] == "auto"

    # stats read the router's trace database from another process
    r = cli("stats", "--db", str(stack["db"]), "--json")
    assert r.returncode == 0, r.stderr
    s = json.loads(r.stdout)
    assert s["requests"] >= 9 and s["errors"] == 0
    assert set(s["by_tier"]) == {"small", "frontier"}
    assert s["cost_usd"] > 0 and s["saved_usd"] > 0
    r = cli("stats", "--db", str(stack["db"]))
    assert f"requests {s['requests']}" in r.stdout

    r = cli("stats", "--db", str(stack["cascade_db"]), "--json")
    cs = json.loads(r.stdout)
    assert cs["escalations"] == 2 and cs["requests"] == 4

    http = httpx.get(f"{url}/", timeout=5)
    assert http.status_code == 200 and "saved" in http.text
