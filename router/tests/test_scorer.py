from sprintzero.config import DEFAULT_WEIGHTS, Routing
from sprintzero.features import estimate_tokens, extract, message_text, request_text
from sprintzero.scorer import contributions, pick, score

from conftest import EASY, HARD, TOOLS


def s(body, headers=None, routing=None):
    routing = routing or Routing()
    return score(extract(body, headers, routing), routing.weights)


def test_easy_scores_below_hard():
    assert s({"messages": EASY}) < s({"messages": HARD})
    assert s({"messages": EASY}) < 0.05


def test_tools_raise_score():
    base = {"messages": [{"role": "user", "content": "what is the weather"}]}
    assert s({**base, "tools": TOOLS}) > s(base)
    assert extract({**base, "functions": [{"name": "x"}]})["tools"] > 0
    with_tool_turn = {"messages": base["messages"] + [{"role": "tool", "content": "sunny"}]}
    assert extract(with_tool_turn)["tools"] > 0


def test_code_fences_raise_score():
    plain = {"messages": [{"role": "user", "content": "look at this please"}]}
    fenced = {"messages": [{"role": "user", "content": "look at this please\n```\nx\n```"}]}
    assert extract(fenced)["code"] > 0
    assert s(fenced) > s(plain)


def test_code_lines_detected():
    f = extract({"messages": [{"role": "user", "content": "def f():\n    return 1\nimport os\n"}]})
    assert f["code"] > 0


def test_reasoning_words_raise_score():
    plain = {"messages": [{"role": "user", "content": "tell me about cats"}]}
    hard = {"messages": [{"role": "user", "content": "prove the theorem and analyze the complexity"}]}
    assert extract(hard)["reasoning"] > 0
    assert s(hard) > s(plain)


def test_customer_tier_raises_score():
    body = {"messages": EASY}
    assert s(body, {"X-SprintZero-Tier": "enterprise"}) > s(body, {"x-sprintzero-tier": "pro"}) > s(body)
    assert extract(body, {"x-sprintzero-tier": "enterprise"})["tier"] == 1.0
    assert extract({**body, "metadata": {"tier": "pro"}})["tier"] == 0.5
    assert extract({**body, "sprintzero": {"tier": "enterprise"}})["tier"] == 1.0
    assert extract(body, {"x-sprintzero-tier": "unknown"})["tier"] == 0.0


def test_length_and_turns():
    long = {"messages": [{"role": "user", "content": "word " * 8000}]}
    assert extract(long)["length"] == 1.0
    many = {"messages": [{"role": "user" if i % 2 else "assistant", "content": "x"} for i in range(24)]}
    assert extract(many)["turns"] == 1.0


def test_message_text_variants():
    assert message_text(None) == ""
    assert message_text([{"type": "text", "text": "a"}, "b"]) == "a\nb"
    assert len(message_text([{"type": "image_url", "image_url": {}}])) > 3000
    txt = request_text([{"role": "assistant", "content": None, "tool_calls": [{"function": {"arguments": '{"q":1}'}}]}])
    assert '{"q":1}' in txt
    assert estimate_tokens("") == 0 and estimate_tokens("abcd") == 1 and estimate_tokens("abcde") == 2


def test_score_bounds_and_weights():
    f = {k: 1.0 for k in DEFAULT_WEIGHTS}
    assert score(f, DEFAULT_WEIGHTS) == 1.0
    assert score({}, DEFAULT_WEIGHTS) == 0.0
    assert score(f, {"length": 0.0}) == 0.0
    c = contributions(f, DEFAULT_WEIGHTS)
    assert abs(sum(c.values()) - 1.0) < 1e-3


def test_pick_two_tier_boundaries():
    t = [0.2]
    assert pick(0.0, t) == 0
    assert pick(0.1999, t) == 0
    assert pick(0.2, t) == 1  # equal to a threshold goes to the higher tier
    assert pick(1.0, t) == 1


def test_pick_three_tiers():
    t = [0.15, 0.35]
    assert pick(0.1, t) == 0
    assert pick(0.15, t) == 1
    assert pick(0.3, t) == 1
    assert pick(0.35, t) == 2
    assert pick(0.9, t) == 2
    assert pick(0.5, []) == 0
