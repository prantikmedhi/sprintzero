import io
import json
import time

import pytest
import yaml

from sprintzero import __version__, cli
from sprintzero.config import load_config
from sprintzero.store import Store

from conftest import raw_config


@pytest.fixture
def conf(tmp_path):
    p = tmp_path / "sprintzero.yaml"
    p.write_text(yaml.safe_dump(raw_config(storage={"path": str(tmp_path / "cfg.db")})))
    return p


def run(capsys, *argv):
    code = cli.main(list(argv))
    out = capsys.readouterr()
    return code, out.out, out.err


def test_help_and_version(capsys):
    code, out, _ = run(capsys)
    assert code == 0 and "serve" in out
    with pytest.raises(SystemExit) as e:
        cli.main(["--version"])
    assert e.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_init_writes_loadable_config(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-x")
    p = tmp_path / "new.yaml"
    code, out, _ = run(capsys, "init", str(p))
    assert code == 0 and "wrote" in out
    cfg = load_config(str(p))
    assert [t.name for t in cfg.tiers] == ["small", "frontier"]
    code, _, err = run(capsys, "init", str(p))
    assert code == 1 and "already exists" in err
    p.write_text("junk")
    assert run(capsys, "init", str(p), "--force")[0] == 0
    assert load_config(str(p)).providers["openai"].api_key == "sk-x"


def test_score(conf, capsys, monkeypatch):
    code, out, _ = run(capsys, "score", "--config", str(conf), "hi")
    assert code == 0 and "→ small (small-m)" in out and "length" in out
    code, out, _ = run(capsys, "score", "--config", str(conf), "debug and refactor this algorithm, analyze trade-offs\n```\nx\n```", "--tools", "2")
    assert "→ frontier (big-m)" in out
    code, out, _ = run(capsys, "score", "--config", str(conf), "hi", "--customer-tier", "enterprise")
    lines = {ln.split()[0]: ln for ln in out.splitlines() if ln.strip()}
    assert "1.000" in lines["tier"]
    monkeypatch.setattr("sys.stdin", io.StringIO("hello from stdin"))
    code, out, _ = run(capsys, "score", "--config", str(conf), "-")
    assert code == 0 and "score" in out


def test_pin_unpin_stats_traces(conf, tmp_path, capsys):
    db = tmp_path / "other.db"
    code, out, _ = run(capsys, "pin", "frontier", "--config", str(conf), "--db", str(db))
    assert code == 0 and "pinned" in out
    assert Store(db).get_state("pin") == "frontier"
    code, _, err = run(capsys, "pin", "ghost", "--config", str(conf), "--db", str(db))
    assert code == 1 and "unknown tier" in err

    s = Store(db)
    now = time.time()
    s.record({"id": "a", "ts": now - 7200, "decision": "auto", "tier": "small", "model": "small-m", "score": 0.1, "status": 200,
              "prompt_tokens": 10, "completion_tokens": 5, "cost_usd": 0.001, "baseline_cost_usd": 0.01, "features": {"length": 0.1}, "routing_ms": 0.2})
    s.record({"id": "b", "ts": now, "decision": "auto", "tier": "frontier", "model": "big-m", "score": 0.5, "status": 200, "escalated": True,
              "escalation_reason": "refusal or uncertainty", "prompt_tokens": 10, "completion_tokens": 5, "cost_usd": 0.011,
              "baseline_cost_usd": 0.01, "routing_ms": 0.4})

    code, out, _ = run(capsys, "stats", "--config", str(conf), "--db", str(db))
    assert code == 0 and "requests 2" in out and "PINNED to frontier" in out and "escalations 1" in out
    code, out, _ = run(capsys, "stats", "--config", str(conf), "--db", str(db), "--json")
    d = json.loads(out)
    assert d["requests"] == 2 and d["cost_usd"] == pytest.approx(0.012) and d["baseline_cost_usd"] == pytest.approx(0.02)
    assert d["saved_usd"] == pytest.approx(0.008) and d["escalation_rate"] == 0.5
    code, out, _ = run(capsys, "stats", "--config", str(conf), "--db", str(db), "--json", "--hours", "1")
    assert json.loads(out)["requests"] == 1

    code, out, _ = run(capsys, "traces", "--config", str(conf), "--db", str(db))
    lines = out.strip().splitlines()
    assert len(lines) == 2 and "tier=small" in lines[0] and "escalated(refusal" in lines[1]
    code, out, _ = run(capsys, "traces", "--config", str(conf), "--db", str(db), "--json", "-n", "1")
    rows = json.loads(out)
    assert len(rows) == 1 and rows[0]["id"] == "b"

    code, out, _ = run(capsys, "unpin", "--config", str(conf), "--db", str(db))
    assert code == 0 and Store(db).get_state("pin") is None
    code, out, _ = run(capsys, "stats", "--config", str(conf), "--db", str(db))
    assert "PINNED" not in out


def test_stats_empty_db(conf, tmp_path, capsys):
    code, out, _ = run(capsys, "stats", "--config", str(conf), "--db", str(tmp_path / "empty.db"))
    assert code == 0 and "requests 0" in out


def test_config_command(conf, capsys):
    code, out, _ = run(capsys, "config", "--config", str(conf))
    assert code == 0
    assert f"source: {conf}" in out and "tier frontier: p1/big-m" in out and "p2/big-backup" in out
    assert "thresholds: [0.2]" in out


def test_config_errors(tmp_path, capsys):
    bad = tmp_path / "bad.yaml"
    bad.write_text(yaml.safe_dump({"providers": {}}))
    code, _, err = run(capsys, "config", "--config", str(bad))
    assert code == 2 and "config error" in err
    code, _, err = run(capsys, "config", "--config", str(tmp_path / "nope.yaml"))
    assert code == 2 and "not found" in err
