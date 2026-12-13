"""Engine against a fake upstream (httpx.MockTransport): routing, pricing, failover, cascade, shadow, auth."""

import httpx
import pytest

from sprintzero.engine import JSONOut, similarity, usage_of

from conftest import EASY, HARD, TOOLS, completion, raw_config

# prices per million tokens; fake usage is 100 prompt / 50 completion
SMALL_COST = (100 * 1.0 + 50 * 2.0) / 1e6
TOP_COST = (100 * 10.0 + 50 * 20.0) / 1e6


async def chat(engine, body, headers=None):
    out = await engine.chat(body, headers or {})
    assert isinstance(out, JSONOut)
    return out


async def test_easy_goes_small_hard_goes_frontier(make_engine, fake):
    e = make_engine()
    out = await chat(e, {"model": "auto", "messages": EASY})
    assert out.status == 200
    assert out.payload["model"] == "small-m-0613"
    assert out.headers["x-sprintzero-tier"] == "small"
    assert out.headers["x-sprintzero-decision"] == "auto"
    meta = out.payload["sprintzero"]
    assert meta["tier"] == "small" and meta["decision"] == "auto" and meta["escalated"] is False
    assert meta["score"] < e.cfg.routing.thresholds[0]
    assert meta["trace_id"] == out.headers["x-sprintzero-trace"]
    u = out.payload["usage"]
    assert u["cost_usd"] == pytest.approx(SMALL_COST)
    assert u["baseline_cost_usd"] == pytest.approx(TOP_COST)
    assert u["prompt_tokens"] == 100 and "estimated" not in u

    out = await chat(e, {"model": "auto", "messages": HARD, "tools": TOOLS})
    assert out.payload["model"] == "big-m-0613"
    assert out.payload["sprintzero"]["tier"] == "frontier"
    assert out.payload["sprintzero"]["score"] >= e.cfg.routing.thresholds[0]
    assert out.payload["usage"]["cost_usd"] == pytest.approx(TOP_COST)
    assert fake.models_called() == ["small-m", "big-m"]
    # router-only fields never reach the upstream; model is rewritten
    assert all("force_model" not in c["body"] and "sprintzero" not in c["body"] for c in fake.calls)
    assert fake.calls[0]["url"] == "http://up1.test/v1/chat/completions"
    assert fake.calls[0]["body"]["stream"] is False


async def test_threshold_boundary_goes_up(make_engine, fake):
    e = make_engine()
    s = e.decide({"messages": EASY}, {}).score
    e.cfg.routing.thresholds = [s]  # score equal to the threshold -> higher tier
    out = await chat(e, {"model": "auto", "messages": EASY})
    assert out.payload["sprintzero"]["tier"] == "frontier"


async def test_three_tiers(make_engine, fake, tmp_path):
    raw = raw_config()
    raw["tiers"].insert(1, {"name": "mid", "model": "mid-m", "provider": "p1", "price": {"input": 4, "output": 8}})
    raw["routing"]["thresholds"] = [0.05, 0.3]
    e = make_engine(raw)
    medium = [{"role": "user", "content": "Compare and evaluate these two plans"}]
    picks = []
    for msgs in (EASY, medium, HARD):
        d = e.decide({"messages": msgs, **({"tools": TOOLS} if msgs is HARD else {})}, {})
        picks.append(d.tier.name)
    assert picks == ["small", "mid", "frontier"]
    out = await chat(e, {"model": "auto", "messages": medium})
    assert out.payload["model"] == "mid-m-0613"


async def test_customer_tier_header_routes_up(make_engine, fake):
    e = make_engine()
    e.cfg.routing.thresholds = [0.1]
    assert e.decide({"messages": EASY}, {}).tier.name == "small"
    assert e.decide({"messages": EASY}, {"X-SprintZero-Tier": "enterprise"}).tier.name == "frontier"


@pytest.mark.parametrize("how", ["body", "header", "sprintzero_block"])
@pytest.mark.parametrize("target, model", [("frontier", "big-m"), ("big-m", "big-m"), ("small", "small-m")])
async def test_force_model(make_engine, fake, how, target, model):
    e = make_engine()
    msgs = HARD if target == "small" else EASY
    body = {"model": "auto", "messages": msgs}
    headers = {}
    if how == "body":
        body["force_model"] = target
    elif how == "header":
        headers["X-SprintZero-Force"] = target
    else:
        body["sprintzero"] = {"force_model": target}
    out = await chat(e, body, headers)
    assert out.payload["sprintzero"]["decision"] == "forced"
    assert fake.models_called() == [model]
    assert out.payload["usage"]["cost_usd"] is not None


async def test_force_fallback_model_uses_its_provider(make_engine, fake):
    e = make_engine()
    out = await chat(e, {"model": "auto", "messages": EASY, "force_model": "big-backup"})
    assert out.status == 200
    assert fake.calls[0]["url"].startswith("http://up2.test/")


async def test_tier_name_as_model_is_forced(make_engine, fake):
    e = make_engine()
    out = await chat(e, {"model": "frontier", "messages": EASY})
    assert out.payload["sprintzero"]["decision"] == "forced"
    assert fake.models_called() == ["big-m"]


async def test_named_model_bypasses_routing(make_engine, fake):
    e = make_engine()
    out = await chat(e, {"model": "some-other-model", "messages": HARD})
    assert out.status == 200
    assert out.payload["sprintzero"]["decision"] == "named"
    assert out.payload["usage"]["cost_usd"] is None
    assert out.payload["usage"]["baseline_cost_usd"] is None
    assert fake.models_called() == ["some-other-model"]
    # provider/model addresses a specific provider
    out = await chat(e, {"model": "p2/llama", "messages": EASY})
    assert fake.calls[-1]["url"].startswith("http://up2.test/") and fake.calls[-1]["body"]["model"] == "llama"
    rows = e.store.recent(5)
    assert {r["decision"] for r in rows} == {"named"}
    assert all(r["cost_usd"] is None for r in rows)


async def test_named_known_tier_model_is_priced(make_engine, fake):
    e = make_engine()
    out = await chat(e, {"model": "small-m", "messages": HARD})
    assert out.payload["sprintzero"]["decision"] == "named"
    assert out.payload["usage"]["cost_usd"] == pytest.approx(SMALL_COST)


async def test_pin_forces_auto_traffic(make_engine, fake):
    e = make_engine()
    e.store.set_state("pin", "frontier")
    out = await chat(e, {"model": "auto", "messages": EASY})
    assert out.payload["sprintzero"]["decision"] == "pinned"
    assert out.payload["model"] == "big-m-0613"
    # pin does not override an explicit force
    out = await chat(e, {"model": "auto", "messages": EASY, "force_model": "small"})
    assert out.payload["sprintzero"]["decision"] == "forced"
    e.store.set_state("pin", None)
    out = await chat(e, {"model": "auto", "messages": EASY})
    assert out.payload["sprintzero"]["decision"] == "auto"
    # an unknown pinned tier is ignored
    e.store.set_state("pin", "ghost")
    out = await chat(e, {"model": "auto", "messages": EASY})
    assert out.payload["sprintzero"]["decision"] == "auto"


async def test_single_tier(make_engine, fake):
    raw = raw_config()
    raw["tiers"] = raw["tiers"][:1]
    raw["routing"].pop("thresholds")
    e = make_engine(raw)
    out = await chat(e, {"model": "auto", "messages": HARD})
    assert out.payload["sprintzero"]["decision"] == "single"
    assert out.payload["usage"]["cost_usd"] == out.payload["usage"]["baseline_cost_usd"]


@pytest.mark.parametrize("failure", [429, 500, 503, "connect"])
async def test_failover_to_fallback(make_engine, fake, failure):
    e = make_engine()
    fake.on("big-m", failure)
    out = await chat(e, {"model": "auto", "messages": EASY, "force_model": "frontier"})
    assert out.status == 200
    assert out.payload["model"] == "big-backup-0613"
    assert fake.models_called() == ["big-m", "big-backup"]
    assert out.payload["sprintzero"]["provider"] == "p2"
    row = e.store.recent(1)[0]
    assert row["provider"] == "p2" and row["status"] == 200


async def test_all_targets_fail_returns_last_error(make_engine, fake):
    e = make_engine()
    fake.on("big-m", 500).on("big-backup", "connect")
    out = await chat(e, {"model": "frontier", "messages": EASY})
    assert out.status == 502
    assert "unreachable" in out.payload["error"]["message"]
    row = e.store.recent(1)[0]
    assert row["status"] == 502 and row["error"]
    assert e.store.stats()["errors"] == 1


async def test_non_retryable_400_passed_through(make_engine, fake):
    e = make_engine()
    err = {"error": {"message": "bad param 'temperature'", "type": "invalid_request_error", "code": "bad"}}
    fake.on("big-m", httpx.Response(400, json=err))
    out = await chat(e, {"model": "frontier", "messages": EASY})
    assert out.status == 400
    assert out.payload == err
    assert fake.models_called() == ["big-m"]  # no failover on 4xx


async def test_empty_messages_rejected(make_engine, fake):
    e = make_engine()
    for body in ({"model": "auto"}, {"messages": []}, {"messages": "hi"}):
        out = await chat(e, body)
        assert out.status == 400
    assert fake.calls == []


async def test_usage_estimated_when_upstream_omits_it(make_engine, fake):
    e = make_engine()
    fake.on("small-m", completion("small-m", "four", usage=False))
    out = await chat(e, {"model": "auto", "messages": EASY})
    u = out.payload["usage"]
    assert u["estimated"] is True
    assert u["completion_tokens"] == 1 and u["prompt_tokens"] >= 1
    assert u["cost_usd"] > 0


# ── auth forwarding ─────────────────────────────────────────────────────

async def test_caller_auth_forwarded_when_provider_key_empty(make_engine, fake):
    e = make_engine()
    await chat(e, {"model": "auto", "messages": EASY}, {"Authorization": "Bearer sk-caller"})
    assert fake.calls[0]["headers"]["authorization"] == "Bearer sk-caller"


async def test_provider_key_replaces_caller_auth(make_engine, fake):
    e = make_engine()
    fake.on("big-m", 503)
    await chat(e, {"model": "frontier", "messages": EASY}, {"authorization": "Bearer sk-caller"})
    assert fake.calls[0]["headers"]["authorization"] == "Bearer sk-caller"  # p1: no key
    assert fake.calls[1]["headers"]["authorization"] == "Bearer sk-provider-2"  # p2: own key


async def test_provider_headers_sent(make_engine, fake):
    raw = raw_config()
    raw["providers"]["p1"]["headers"] = {"x-org": "acme"}
    e = make_engine(raw)
    await chat(e, {"model": "auto", "messages": EASY})
    assert fake.calls[0]["headers"]["x-org"] == "acme"
    assert "authorization" not in fake.calls[0]["headers"]


# ── cascade ─────────────────────────────────────────────────────────────

async def test_cascade_good_small_answer_served(make_engine, fake):
    e = make_engine(mode="cascade")
    out = await chat(e, {"model": "auto", "messages": EASY})
    assert out.payload["model"] == "small-m-0613"
    assert out.payload["sprintzero"]["escalated"] is False
    assert out.payload["usage"]["cost_usd"] == pytest.approx(SMALL_COST)
    assert fake.models_called() == ["small-m"]


@pytest.mark.parametrize(
    "bad, body_extra, reason",
    [
        (completion("small-m", "I'm sorry, but I can't help with that."), {}, "refusal"),
        (completion("small-m", "I can’t assist with that request."), {}, "refusal"),  # curly apostrophe
        (completion("small-m", ""), {}, "empty"),
        (completion("small-m", None), {}, "empty"),
        (completion("small-m", "The answer is", finish="length"), {}, "truncated"),
        (completion("small-m", "not json {"), {"response_format": {"type": "json_object"}}, "invalid JSON"),
        (completion("small-m", "", tool_calls=[{"id": "c1", "type": "function", "function": {"name": "f", "arguments": "{oops"}}]), {}, "malformed"),
        (completion("small-m", "x", finish="content_filter"), {}, "content filter"),
        ({"id": "x", "choices": []}, {}, "no choices"),
    ],
)
async def test_cascade_escalates_bad_small_answers(make_engine, fake, bad, body_extra, reason):
    e = make_engine(mode="cascade")
    fake.on("small-m", bad)
    out = await chat(e, {"model": "auto", "messages": EASY, **body_extra})
    assert out.status == 200
    assert out.payload["model"] == "big-m-0613"
    meta = out.payload["sprintzero"]
    assert meta["escalated"] is True and reason in meta["escalation_reason"]
    assert meta["tier"] == "frontier"
    assert out.headers["x-sprintzero-escalated"] == meta["escalation_reason"]
    assert fake.models_called() == ["small-m", "big-m"]
    small_cost = SMALL_COST if bad.get("usage") else 0  # 'no choices' payload carries no usage; estimated
    assert out.payload["usage"]["cost_usd"] >= TOP_COST
    if bad.get("usage"):
        assert out.payload["usage"]["cost_usd"] == pytest.approx(TOP_COST + small_cost)
    row = e.store.recent(1)[0]
    assert row["escalated"] == 1 and row["tier"] == "frontier" and reason in row["escalation_reason"]
    assert e.store.stats()["escalations"] == 1


async def test_cascade_valid_json_passes(make_engine, fake):
    e = make_engine(mode="cascade")
    fake.on("small-m", completion("small-m", '{"a": 1}'))
    out = await chat(e, {"model": "auto", "messages": EASY, "response_format": {"type": "json_object"}})
    assert out.payload["sprintzero"]["escalated"] is False


async def test_cascade_truncation_ok_when_max_tokens_set(make_engine, fake):
    e = make_engine(mode="cascade")
    fake.on("small-m", completion("small-m", "The answer is", finish="length"))
    out = await chat(e, {"model": "auto", "messages": EASY, "max_tokens": 3})
    assert out.payload["sprintzero"]["escalated"] is False


async def test_cascade_upstream_error_escalates(make_engine, fake):
    e = make_engine(mode="cascade")
    fake.on("small-m", 500)
    out = await chat(e, {"model": "auto", "messages": EASY})
    assert out.payload["sprintzero"]["escalation_reason"] == "upstream 500"
    assert out.payload["usage"]["cost_usd"] == pytest.approx(TOP_COST)  # failed call is not charged


async def test_cascade_skipped_for_hard_forced_and_pinned(make_engine, fake):
    e = make_engine(mode="cascade")
    fake.on("small-m", completion("small-m", "I can't help with that."))
    await chat(e, {"model": "auto", "messages": HARD, "tools": TOOLS})
    await chat(e, {"model": "auto", "messages": EASY, "force_model": "small"})
    assert fake.models_called() == ["big-m", "small-m"]


def judge_rule(grade):
    def rule(body, request):
        assert body["max_tokens"] == 4 and body["messages"][0]["role"] == "system"
        assert "ANSWER:" in body["messages"][1]["content"]
        return httpx.Response(200, json=completion("judge-m", str(grade), usage={"prompt_tokens": 1000, "completion_tokens": 1}))
    return rule


def judge_config():
    raw = raw_config()
    raw["tiers"].insert(1, {"name": "judge", "model": "judge-m", "provider": "p1", "price": {"input": 1, "output": 1}})
    raw["routing"]["thresholds"] = [0.2, 0.9]
    raw["cascade"] = {"judge": "judge", "judge_bar": 7}
    return raw


async def test_cascade_judge_passes(make_engine, fake):
    e = make_engine(judge_config(), mode="cascade")
    fake.rules["judge-m"] = judge_rule(9)
    out = await chat(e, {"model": "auto", "messages": EASY})
    assert out.payload["sprintzero"]["escalated"] is False
    assert fake.models_called() == ["small-m", "judge-m"]
    judge_cost = 1001 / 1e6
    assert out.payload["usage"]["cost_usd"] == pytest.approx(SMALL_COST + judge_cost)


async def test_cascade_judge_escalates(make_engine, fake):
    e = make_engine(judge_config(), mode="cascade")
    fake.rules["judge-m"] = judge_rule(3)
    out = await chat(e, {"model": "auto", "messages": EASY})
    meta = out.payload["sprintzero"]
    assert meta["escalated"] is True and meta["escalation_reason"] == "judge graded 3/10"
    assert fake.models_called() == ["small-m", "judge-m", "big-m"]
    assert out.payload["usage"]["cost_usd"] == pytest.approx(SMALL_COST + 1001 / 1e6 + TOP_COST)


async def test_cascade_judge_failure_is_lenient(make_engine, fake):
    e = make_engine(judge_config(), mode="cascade")
    fake.on("judge-m", 400)
    out = await chat(e, {"model": "auto", "messages": EASY})
    assert out.payload["sprintzero"]["escalated"] is False


# ── shadow ──────────────────────────────────────────────────────────────

async def test_shadow_serves_top_and_records_similarity(make_engine, fake):
    e = make_engine(shadow=True)
    out = await chat(e, {"model": "auto", "messages": EASY})
    assert out.payload["model"] == "big-m-0613"
    assert out.payload["sprintzero"]["decision"] == "shadow"
    assert out.payload["sprintzero"]["tier"] == "frontier"
    await e.aclose()
    assert sorted(fake.models_called()) == ["big-m", "small-m"]
    row = e.store.recent(1)[0]
    assert row["decision"] == "shadow" and row["tier"] == "frontier"
    assert row["shadow_tier"] == "small" and row["shadow_model"] == "small-m-0613"
    assert row["shadow_similarity"] == pytest.approx(similarity("answer from big-m", "answer from small-m"))
    assert 0 < row["shadow_similarity"] < 1
    assert row["shadow_cost_usd"] == pytest.approx(SMALL_COST)
    st = e.store.stats()
    assert st["shadow"]["compared"] == 1 and st["shadow"]["mean_similarity"] == pytest.approx(row["shadow_similarity"])


async def test_shadow_failure_does_not_break(make_engine, fake):
    e = make_engine(shadow=True)
    fake.on("small-m", 500)
    out = await chat(e, {"model": "auto", "messages": EASY})
    assert out.status == 200
    await e.aclose()
    row = e.store.recent(1)[0]
    assert row["shadow_tier"] == "small" and row["shadow_similarity"] is None


async def test_shadow_not_for_hard_requests(make_engine, fake):
    e = make_engine(shadow=True)
    out = await chat(e, {"model": "auto", "messages": HARD, "tools": TOOLS})
    await e.aclose()
    assert out.payload["sprintzero"]["decision"] == "auto"
    assert fake.models_called() == ["big-m"]


# ── traces and stats ────────────────────────────────────────────────────

async def test_traces_and_stats_sums(make_engine, fake):
    e = make_engine()
    await chat(e, {"model": "auto", "messages": EASY})
    await chat(e, {"model": "auto", "messages": EASY})
    await chat(e, {"model": "auto", "messages": HARD, "tools": TOOLS})
    fake.on("big-m", 400)
    await chat(e, {"model": "frontier", "messages": EASY})
    rows = e.store.recent(10)
    assert len(rows) == 4
    assert all(r["features"] and "length" in r["features"] and "_tokens" not in r["features"] for r in rows)
    assert all(r["routing_ms"] is not None and r["latency_ms"] is not None for r in rows)
    st = e.store.stats()
    assert st["requests"] == 4
    assert st["errors"] == 1
    assert st["cost_usd"] == pytest.approx(2 * SMALL_COST + TOP_COST, abs=1e-6)
    assert st["baseline_cost_usd"] == pytest.approx(3 * TOP_COST, abs=1e-6)
    assert st["saved_usd"] == pytest.approx(2 * (TOP_COST - SMALL_COST), abs=1e-6)
    assert st["saved_pct"] == pytest.approx(100 * 2 * (TOP_COST - SMALL_COST) / (3 * TOP_COST), abs=0.01)
    assert st["by_tier"]["small"]["requests"] == 2 and st["by_tier"]["frontier"]["requests"] == 2
    assert st["prompt_tokens"] == 300 and st["completion_tokens"] == 150
    assert st["escalations"] == 0 and st["escalation_rate"] == 0.0
    assert st["routing_ms_p50"] >= 0
    assert e.store.stats(since=rows[0]["ts"] + 1)["requests"] == 0


def test_helpers():
    assert usage_of({}) == (None, None)
    assert usage_of({"usage": {"prompt_tokens": 3, "completion_tokens": 4}}) == (3, 4)
    assert similarity("", "") == 1.0
    assert similarity("abc", "abc") == 1.0


def test_models_list(make_engine):
    e = make_engine()
    ids = [m["id"] for m in e.models()]
    assert ids == ["auto", "small", "frontier"]
