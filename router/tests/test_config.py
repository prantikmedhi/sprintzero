from pathlib import Path

import pytest

from sprintzero import config as C
from sprintzero.config import ConfigError, from_dict, from_env, load_config

from conftest import raw_config


def test_from_dict_basic(tmp_path):
    cfg = from_dict(raw_config(storage={"path": str(tmp_path / "x.db")}), source="t")
    assert [t.name for t in cfg.tiers] == ["small", "frontier"]
    assert cfg.top.name == "frontier"
    assert cfg.providers["p2"].base_url == "http://up2.test/v1"  # trailing slash stripped
    assert cfg.providers["p1"].api_key is None
    assert cfg.tier_index("frontier") == 1
    assert cfg.tier_for_model("big-backup").name == "frontier"
    assert cfg.tier("nope") is None
    assert [(t.provider, t.model) for t in cfg.top.targets()] == [("p1", "big-m"), ("p2", "big-backup")]
    assert cfg.db_path == tmp_path / "x.db"
    assert cfg.top.price.cost(1_000_000, 1_000_000) == 30.0


@pytest.mark.parametrize(
    "mutate, msg",
    [
        (lambda r: r.update(providers={}), "provider"),
        (lambda r: r["providers"].update(bad={"api_key": "x"}), "base_url"),
        (lambda r: r["tiers"][0].update(provider="ghost"), "unknown provider"),
        (lambda r: r["tiers"][1]["fallbacks"][0].update(provider="ghost"), "unknown provider"),
        (lambda r: r.update(tiers=[]), "tier"),
        (lambda r: r["tiers"][0].pop("model"), "model"),
        (lambda r: r["tiers"][1].update(name="small"), "unique"),
        (lambda r: r["routing"].update(thresholds=[0.2, 0.5]), "needs 1"),
        (lambda r: r["routing"].update(mode="yolo"), "mode"),
        (lambda r: r.update(cascade={"judge": "nope"}), "judge"),
    ],
)
def test_from_dict_errors(mutate, msg):
    raw = raw_config()
    mutate(raw)
    with pytest.raises(ConfigError, match=msg):
        from_dict(raw)


def test_thresholds_unsorted_and_three_tiers():
    raw = raw_config()
    raw["tiers"].insert(1, {"name": "mid", "model": "mid-m", "provider": "p1"})
    raw["routing"]["thresholds"] = [0.5, 0.2]
    with pytest.raises(ConfigError, match="ascending"):
        from_dict(raw)
    raw["routing"]["thresholds"] = [0.2]
    with pytest.raises(ConfigError, match="needs 2"):
        from_dict(raw)
    raw["routing"]["thresholds"] = [0.2, 0.5]
    assert from_dict(raw).routing.thresholds == [0.2, 0.5]
    raw["routing"].pop("thresholds")
    t = from_dict(raw).routing.thresholds
    assert t == C.default_thresholds(3) and len(t) == 2 and t == sorted(t)


def test_default_thresholds_shape():
    assert C.default_thresholds(1) == []
    assert len(C.default_thresholds(2)) == 1
    for n in (3, 4, 5):
        t = C.default_thresholds(n)
        assert len(t) == n - 1 and t == sorted(t)


def test_tier_defaults_to_first_provider_and_fallback_model():
    raw = raw_config()
    raw["tiers"][0].pop("provider")
    raw["tiers"][1]["fallbacks"] = [{"provider": "p2"}]
    cfg = from_dict(raw)
    assert cfg.tiers[0].provider == "p1"
    assert cfg.top.fallbacks[0].model == "big-m"


def test_interpolation(monkeypatch):
    monkeypatch.setenv("SZ_T_KEY", "sk-env")
    monkeypatch.delenv("SZ_T_MISSING", raising=False)
    monkeypatch.setenv("SZ_T_EMPTY", "")
    raw = raw_config()
    raw["providers"]["p1"]["api_key"] = "${SZ_T_KEY}"
    raw["providers"]["p1"]["base_url"] = "${SZ_T_MISSING:-http://fallback.test/v1}"
    raw["providers"]["p2"]["api_key"] = "${SZ_T_MISSING}"
    raw["providers"]["p2"]["headers"] = {"x-a": "pre-${SZ_T_KEY}-post", "x-b": "${SZ_T_EMPTY:-dflt}"}
    cfg = from_dict(raw)
    assert cfg.providers["p1"].api_key == "sk-env"
    assert cfg.providers["p1"].base_url == "http://fallback.test/v1"
    assert cfg.providers["p2"].api_key is None
    assert cfg.providers["p2"].headers["x-a"] == "pre-sk-env-post"
    # shell semantics: ${VAR:-default} also applies when VAR is set but empty
    assert cfg.providers["p2"].headers["x-b"] == "dflt"


def test_server_settings():
    raw = raw_config(server={"api_keys": "k1, k2,", "admin_token": 12345, "port": "9000"})
    cfg = from_dict(raw)
    assert cfg.server.api_keys == ["k1", "k2"]
    assert cfg.server.admin_token == "12345"
    assert cfg.server.port == 9000


def test_from_env_defaults(monkeypatch, tmp_path):
    for k in list(__import__("os").environ):
        if k.startswith("SPRINTZERO_") and k != "SPRINTZERO_HOME":
            monkeypatch.delenv(k)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    cfg = from_env()
    assert cfg.source == "environment"
    assert [(t.name, t.model) for t in cfg.tiers] == [("small", "gpt-4o-mini"), ("frontier", "gpt-4o")]
    assert cfg.providers["default"].base_url == "https://api.openai.com/v1"
    assert cfg.providers["default"].api_key is None
    assert cfg.tiers[0].price.input == 0.15 and cfg.top.price.output == 10.0
    assert cfg.routing.mode == "direct"
    assert cfg.routing.thresholds == C.default_thresholds(2)

    monkeypatch.setenv("OPENAI_API_KEY", "sk-o")
    monkeypatch.setenv("SPRINTZERO_SMALL_MODEL", "tiny")
    monkeypatch.setenv("SPRINTZERO_SMALL_INPUT_PRICE", "0.5")
    monkeypatch.setenv("SPRINTZERO_MODE", "cascade")
    monkeypatch.setenv("SPRINTZERO_BASE_URL", "http://local:1/v1")
    cfg = from_env()
    assert cfg.tiers[0].model == "tiny" and cfg.tiers[0].price.input == 0.5 and cfg.tiers[0].price.output == 0.0
    assert cfg.providers["default"].api_key == "sk-o"
    assert cfg.routing.mode == "cascade"


def test_load_config_falls_back_to_env(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv(C.CONFIG_ENV, raising=False)
    monkeypatch.setattr(C, "HOME", tmp_path / "home")
    assert load_config().source == "environment"
    with pytest.raises(ConfigError, match="not found"):
        load_config(str(tmp_path / "missing.yaml"))


def test_template_parses(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-template")
    p = tmp_path / "sprintzero.yaml"
    p.write_text(C.TEMPLATE)
    cfg = load_config(str(p))
    assert cfg.source == str(p)
    assert [t.name for t in cfg.tiers] == ["small", "frontier"]
    assert cfg.providers["openai"].api_key == "sk-template"
    assert len(cfg.routing.thresholds) == 1
    assert cfg.cascade.judge is None and cfg.cascade.judge_bar == 7
    assert cfg.server.api_keys == [] and cfg.server.admin_token is None
    assert cfg.db_path == Path("~/.sprintzero/sprintzero.db").expanduser()


def test_config_env_var_and_cwd(monkeypatch, tmp_path):
    p = tmp_path / "custom.yaml"
    p.write_text(C.TEMPLATE)
    monkeypatch.setenv(C.CONFIG_ENV, str(p))
    assert load_config().source == str(p)
    monkeypatch.delenv(C.CONFIG_ENV)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "sprintzero.yaml").write_text(C.TEMPLATE)
    assert load_config().source == "sprintzero.yaml"
