import json
from pathlib import Path

import pytest
import yaml

from sprintzero import cli
from sprintzero.config import from_dict, load_config
from sprintzero.features import extract
from sprintzero.replay import read_jsonl, replay, split_record
from sprintzero.scorer import pick, score
from sprintzero.tune import evaluate, load_eval, tune

from conftest import EASY, HARD, TOOLS, raw_config

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def write_jsonl(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n\n")
    return path


def cfg():
    return from_dict(raw_config())


def test_split_record_shapes():
    bare = {"model": "auto", "messages": EASY}
    assert split_record(bare) == (bare, None, {})
    req, resp, _ = split_record({"request": bare, "response": {"usage": {"prompt_tokens": 1}}})
    assert req == bare and resp == {"usage": {"prompt_tokens": 1}}
    batch = {"custom_id": "a", "body": bare, "response": {"status_code": 200, "body": {"choices": [], "usage": {}}}}
    req, resp, _ = split_record(batch)
    assert req == bare and resp == {"choices": [], "usage": {}}
    nested = {"request": {"body": bare}, "headers": {"X-SprintZero-Tier": "pro"}}
    req, resp, h = split_record(nested)
    assert req == bare and resp is None and h == {"X-SprintZero-Tier": "pro"}


def test_replay_prices_all_shapes(tmp_path):
    c = cfg()
    hard = {"model": "auto", "messages": HARD, "tools": TOOLS}
    rows = [
        {"model": "auto", "messages": EASY},  # bare: output assumed (300)
        {"model": "auto", "messages": EASY, "max_tokens": 10},  # bare with max_tokens: 10
        {"request": hard, "response": {"usage": {"prompt_tokens": 1000, "completion_tokens": 500}}},
        {"custom_id": "x", "body": {"model": "auto", "messages": EASY},
         "response": {"status_code": 200, "body": {"choices": [{"message": {"content": "abcdefgh"}}]}}},  # 2 tokens est.
        {"model": "auto"},  # skipped
    ]
    p = write_jsonl(tmp_path / "log.jsonl", rows)
    r = replay(c, p, keep_rows=True)
    assert r.requests == 4 and r.skipped == 1
    assert r.by_tier == {"small": 3, "frontier": 1}
    assert r.estimated_outputs == 3
    cts = [row["completion_tokens"] for row in r.rows]
    assert cts == [300, 10, 500, 2]
    small, top = c.tiers[0].price, c.top.price
    expected_base = sum(top.cost(row["prompt_tokens"], row["completion_tokens"]) for row in r.rows)
    expected_routed = sum(
        (small if row["tier"] == "small" else top).cost(row["prompt_tokens"], row["completion_tokens"]) for row in r.rows
    )
    assert r.baseline_usd == pytest.approx(expected_base)
    assert r.routed_usd == pytest.approx(expected_routed)
    assert r.rows[2]["cost_usd"] == pytest.approx(top.cost(1000, 500))
    assert r.saved_usd == pytest.approx(expected_base - expected_routed)
    assert 0 < r.saved_pct < 100
    d = r.as_dict()
    assert d["requests"] == 4 and d["total_usd"] == pytest.approx(r.routed_usd, abs=1e-6)

    esc = replay(c, p, escalation_rate=0.5)
    small_rows_base = sum(top.cost(row["prompt_tokens"], row["completion_tokens"]) for row in r.rows if row["tier"] == "small")
    assert esc.escalation_usd == pytest.approx(0.5 * small_rows_base)


def test_replay_bad_input(tmp_path):
    p = tmp_path / "bad.jsonl"
    p.write_text('{"messages": []}\nnot json\n')
    with pytest.raises(ValueError, match=":2:"):
        replay(cfg(), p)
    p.write_text("[1, 2]\n")
    with pytest.raises(ValueError, match="JSON object"):
        list(read_jsonl(p))


def eval_rows():
    rows = []
    easy = ["hi", "hello there", "what time is it", "thanks!", "say yes", "name a colour", "spell cat", "ok"]
    for t in easy:
        rows.append({"messages": [{"role": "user", "content": t}], "label": "small"})
    hard = [
        HARD_TEXT_VARIANT(i) for i in range(10)
    ]
    for t in hard:
        rows.append({"messages": [{"role": "user", "content": t}], "label": "frontier"})
    rows.append({"messages": [{"role": "user", "content": "tiny but hard"}], "pass_small": False})
    rows.append({"body": {"messages": [{"role": "user", "content": "fine"}]}, "label": True})  # bool -> top
    return rows


def HARD_TEXT_VARIANT(i):
    words = ["prove", "derive", "analyze", "refactor", "debug", "optimize", "design", "evaluate", "critique", "plan"]
    return f"Please {words[i]} and {words[(i + 3) % 10]} this step by step:\n```\ndef f{i}(x):\n    return x * {i}\n```"


def test_load_eval_label_forms(tmp_path):
    c = cfg()
    p = write_jsonl(tmp_path / "e.jsonl", eval_rows())
    items = load_eval(c, p)
    assert len(items) == 20
    assert [lab for _, lab in items].count(1) == 12
    bad = write_jsonl(tmp_path / "bad.jsonl", [{"messages": EASY, "label": "huge"}])
    with pytest.raises(ValueError, match="label"):
        load_eval(c, bad)
    with pytest.raises(ValueError, match="messages"):
        load_eval(c, write_jsonl(tmp_path / "nm.jsonl", [{"label": "small"}]))
    with pytest.raises(ValueError, match="no items"):
        load_eval(c, write_jsonl(tmp_path / "empty.jsonl", []))


@pytest.mark.parametrize("target", [1.0, 0.9, 0.8])
def test_tune_hits_target_recall(tmp_path, target):
    c = cfg()
    p = write_jsonl(tmp_path / "e.jsonl", eval_rows())
    res = tune(c, p, target_recall=target)
    assert res.recall >= target
    assert len(res.thresholds) == 1
    assert res.previous == c.routing.thresholds
    assert res.n == 20
    # thresholds are as high as possible: the next representable step up would miss the target
    items = load_eval(c, p)
    higher = evaluate(c, items, [round(res.thresholds[0] + 2e-4, 4)])
    assert higher.recall < target or res.thresholds[0] >= 1.0
    assert sum(sum(r.values()) for r in res.confusion.values()) == 20
    assert res.accuracy + res.over_routed + res.under_routed == pytest.approx(1.0)


def test_tune_three_tiers_keeps_recall_when_fixing_order(tmp_path):
    """Items labelled 'mid' score high, the only 'frontier' item scores low. Making thresholds ascending must
    not throw away recall at the top boundary."""
    raw = raw_config()
    raw["tiers"].insert(1, {"name": "mid", "model": "mid-m", "provider": "p1"})
    raw["routing"]["thresholds"] = [0.2, 0.4]
    c = from_dict(raw)
    rows = [{"messages": [{"role": "user", "content": HARD_TEXT_VARIANT(i)}], "label": "mid"} for i in range(10)]
    rows += [{"messages": [{"role": "user", "content": HARD_TEXT_VARIANT(i) + " again"}], "label": "mid"} for i in range(9)]
    rows.append({"messages": [{"role": "user", "content": "hi"}], "label": "frontier"})
    rows += [{"messages": [{"role": "user", "content": "ok"}], "label": "small"}] * 5
    p = write_jsonl(tmp_path / "e3.jsonl", rows)
    res = tune(c, p, target_recall=0.95)
    assert res.thresholds == sorted(res.thresholds)
    assert res.recall >= 0.95


def test_cli_tune_write(tmp_path, capsys):
    conf = tmp_path / "sprintzero.yaml"
    raw = raw_config(storage={"path": str(tmp_path / "t.db")})
    conf.write_text(yaml.safe_dump(raw))
    p = write_jsonl(tmp_path / "e.jsonl", eval_rows())
    assert cli.main(["tune", "--config", str(conf), "--eval", str(p), "--recall", "0.9"]) == 0
    out = capsys.readouterr().out
    assert "recall" in out and "--write" in out
    assert load_config(str(conf)).routing.thresholds == [0.2]  # unchanged without --write
    assert cli.main(["tune", "--config", str(conf), "--eval", str(p), "--recall", "0.9", "--write"]) == 0
    new = load_config(str(conf)).routing.thresholds
    expected = tune(from_dict(raw), p, target_recall=0.9).thresholds
    assert new == expected
    assert "wrote thresholds" in capsys.readouterr().out
    # the routed share of hard prompts meets the target with the written thresholds
    c = load_config(str(conf))
    items = load_eval(c, p)
    need = [s for s, lab in items if lab == 1]
    assert sum(pick(s, new) == 1 for s in need) / len(need) >= 0.9


def test_cli_replay(tmp_path, capsys):
    conf = tmp_path / "sz.yaml"
    conf.write_text(yaml.safe_dump(raw_config()))
    p = write_jsonl(tmp_path / "log.jsonl", [{"model": "auto", "messages": EASY}, {"request": {"messages": HARD}, "response": {"usage": {"prompt_tokens": 10, "completion_tokens": 10}}}])
    assert cli.main(["replay", "--config", str(conf), str(p), "--json"]) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["requests"] == 2
    assert cli.main(["replay", "--config", str(conf), str(p), "--escalation-rate", "0.1"]) == 0
    out = capsys.readouterr().out
    assert "replayed 2 requests" in out and "saved" in out and "escalations" in out
    assert cli.main(["replay", "--config", str(conf), str(tmp_path / "missing.jsonl")]) == 2


@pytest.mark.skipif(not (EXAMPLES / "logs.jsonl").exists(), reason="examples not present")
def test_examples_smoke(tmp_path, capsys):
    conf = tmp_path / "sz.yaml"
    conf.write_text(yaml.safe_dump(raw_config()))
    c = load_config(str(conf))
    r = replay(c, EXAMPLES / "logs.jsonl")
    assert r.requests > 0 and r.saved_usd >= 0
    res = tune(c, EXAMPLES / "evals.jsonl", target_recall=0.9)
    assert res.recall >= 0.9
    assert cli.main(["replay", "--config", str(conf), str(EXAMPLES / "logs.jsonl")]) == 0
    assert cli.main(["tune", "--config", str(conf), "--eval", str(EXAMPLES / "evals.jsonl")]) == 0


def test_scores_consistent_between_replay_and_engine():
    c = cfg()
    body = {"messages": HARD, "tools": TOOLS}
    assert pick(score(extract(body, {}, c.routing), c.routing.weights), c.routing.thresholds) == 1
