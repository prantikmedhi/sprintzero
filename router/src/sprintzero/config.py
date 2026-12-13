"""Configuration: providers, tiers (cheapest first), routing, cascade, shadow and storage."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

DEFAULT_WEIGHTS: Dict[str, float] = {
    "length": 0.20,
    "tools": 0.15,
    "code": 0.25,
    "reasoning": 0.20,
    "tier": 0.15,
    "turns": 0.05,
}
DEFAULT_CUSTOMER_TIERS: Dict[str, float] = {"free": 0.0, "pro": 0.5, "enterprise": 1.0}

CONFIG_ENV = "SPRINTZERO_CONFIG"
HOME = Path(os.environ.get("SPRINTZERO_HOME", Path.home() / ".sprintzero"))


class ConfigError(ValueError):
    pass


@dataclass
class Price:
    input: float = 0.0  # USD per million input tokens
    output: float = 0.0  # USD per million output tokens

    def cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        return (prompt_tokens * self.input + completion_tokens * self.output) / 1_000_000


@dataclass
class Provider:
    name: str
    base_url: str
    api_key: Optional[str] = None  # None/empty: forward the caller's Authorization header
    headers: Dict[str, str] = field(default_factory=dict)
    timeout: float = 120.0
    stream_usage: bool = True  # ask for usage in streams (stream_options.include_usage)


@dataclass
class Target:
    provider: str
    model: str


@dataclass
class Tier:
    name: str
    model: str
    provider: str
    price: Price
    fallbacks: List[Target] = field(default_factory=list)

    def targets(self) -> List[Target]:
        return [Target(self.provider, self.model), *self.fallbacks]


@dataclass
class Routing:
    mode: str = "direct"  # direct | cascade
    thresholds: List[float] = field(default_factory=list)
    weights: Dict[str, float] = field(default_factory=lambda: dict(DEFAULT_WEIGHTS))
    customer_tiers: Dict[str, float] = field(default_factory=lambda: dict(DEFAULT_CUSTOMER_TIERS))
    tier_header: str = "x-sprintzero-tier"


@dataclass
class Cascade:
    judge: Optional[str] = None  # optional tier name used to grade cheap answers
    judge_bar: int = 7  # 1-10; answers graded below this escalate
    check_refusals: bool = True


@dataclass
class Server:
    host: str = "127.0.0.1"
    port: int = 8080
    api_keys: List[str] = field(default_factory=list)  # empty: no client auth
    admin_token: Optional[str] = None


@dataclass
class Config:
    providers: Dict[str, Provider]
    tiers: List[Tier]
    routing: Routing = field(default_factory=Routing)
    cascade: Cascade = field(default_factory=Cascade)
    shadow: bool = False
    db_path: Path = field(default_factory=lambda: HOME / "sprintzero.db")
    server: Server = field(default_factory=Server)
    source: Optional[str] = None

    @property
    def top(self) -> Tier:
        return self.tiers[-1]

    def tier(self, name: str) -> Optional[Tier]:
        for t in self.tiers:
            if t.name == name:
                return t
        return None

    def tier_index(self, name: str) -> int:
        for i, t in enumerate(self.tiers):
            if t.name == name:
                return i
        raise KeyError(name)

    def tier_for_model(self, model: str) -> Optional[Tier]:
        for t in self.tiers:
            if t.model == model or any(f.model == model for f in t.fallbacks):
                return t
        return None


# ── loading ──────────────────────────────────────────────────────────────

_ENV = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}")


def _interp(value: Any) -> Any:
    if isinstance(value, str):
        # shell semantics: ${VAR:-default} applies when VAR is unset or empty
        return _ENV.sub(lambda m: os.environ.get(m.group(1)) or m.group(2) or "", value)
    if isinstance(value, list):
        return [_interp(v) for v in value]
    if isinstance(value, dict):
        return {k: _interp(v) for k, v in value.items()}
    return value


def default_thresholds(n: int) -> List[float]:
    if n <= 1:
        return []
    if n == 2:
        return [0.2]
    return [round(0.15 + 0.2 * i / (n - 2), 3) for i in range(n - 1)]


def from_dict(raw: Dict[str, Any], source: Optional[str] = None) -> Config:
    raw = _interp(raw or {})
    provs: Dict[str, Provider] = {}
    for name, p in (raw.get("providers") or {}).items():
        if not isinstance(p, dict) or not p.get("base_url"):
            raise ConfigError(f"provider '{name}' needs a base_url")
        provs[name] = Provider(
            name=name,
            base_url=str(p["base_url"]).rstrip("/"),
            api_key=p.get("api_key") or None,
            headers={str(k): str(v) for k, v in (p.get("headers") or {}).items()},
            timeout=float(p.get("timeout", 120)),
            stream_usage=bool(p.get("stream_usage", True)),
        )
    if not provs:
        raise ConfigError("at least one provider is required")

    tiers: List[Tier] = []
    for t in raw.get("tiers") or []:
        for key in ("name", "model"):
            if not t.get(key):
                raise ConfigError(f"every tier needs '{key}'")
        prov = t.get("provider") or next(iter(provs))
        if prov not in provs:
            raise ConfigError(f"tier '{t['name']}' uses unknown provider '{prov}'")
        price = t.get("price") or {}
        fbs = []
        for f in t.get("fallbacks") or []:
            fp = f.get("provider") or prov
            if fp not in provs:
                raise ConfigError(f"fallback for '{t['name']}' uses unknown provider '{fp}'")
            fbs.append(Target(fp, f.get("model") or t["model"]))
        tiers.append(
            Tier(
                name=str(t["name"]),
                model=str(t["model"]),
                provider=prov,
                price=Price(float(price.get("input", 0)), float(price.get("output", 0))),
                fallbacks=fbs,
            )
        )
    if not tiers:
        raise ConfigError("at least one tier is required (cheapest first)")
    if len({t.name for t in tiers}) != len(tiers):
        raise ConfigError("tier names must be unique")

    r = raw.get("routing") or {}
    mode = r.get("mode", "direct")
    if mode not in ("direct", "cascade"):
        raise ConfigError("routing.mode must be 'direct' or 'cascade'")
    thresholds = [float(x) for x in (r.get("thresholds") or default_thresholds(len(tiers)))]
    if len(thresholds) != len(tiers) - 1:
        raise ConfigError(f"routing.thresholds needs {len(tiers) - 1} value(s) for {len(tiers)} tiers")
    if thresholds != sorted(thresholds):
        raise ConfigError("routing.thresholds must be ascending")
    weights = dict(DEFAULT_WEIGHTS)
    weights.update({k: float(v) for k, v in (r.get("weights") or {}).items()})
    ctiers = dict(DEFAULT_CUSTOMER_TIERS)
    ctiers.update({str(k): float(v) for k, v in (r.get("customer_tiers") or {}).items()})
    routing = Routing(mode, thresholds, weights, ctiers, str(r.get("tier_header", "x-sprintzero-tier")).lower())

    c = raw.get("cascade") or {}
    cascade = Cascade(c.get("judge") or None, int(c.get("judge_bar", 7)), bool(c.get("check_refusals", True)))
    if cascade.judge and not any(t.name == cascade.judge for t in tiers):
        raise ConfigError(f"cascade.judge '{cascade.judge}' is not a tier name")

    s = raw.get("server") or {}
    keys = s.get("api_keys") or []
    if isinstance(keys, str):
        keys = [k.strip() for k in keys.split(",") if k.strip()]
    server = Server(
        host=str(s.get("host", "127.0.0.1")),
        port=int(s.get("port", 8080)),
        api_keys=[str(k) for k in keys if k],
        admin_token=str(s["admin_token"]) if s.get("admin_token") else None,
    )
    st = raw.get("storage") or {}
    db = Path(os.path.expanduser(str(st.get("path", HOME / "sprintzero.db"))))
    return Config(provs, tiers, routing, cascade, bool(raw.get("shadow", False)), db, server, source)


def from_env() -> Config:
    """Zero-config: one OpenAI-compatible provider and two tiers, from environment variables."""
    small = os.environ.get("SPRINTZERO_SMALL_MODEL", "gpt-4o-mini")
    frontier = os.environ.get("SPRINTZERO_FRONTIER_MODEL", "gpt-4o")
    known = {"gpt-4o-mini": (0.15, 0.60), "gpt-4o": (2.50, 10.00)}

    def price(model: str, prefix: str):
        di, do = known.get(model, (0.0, 0.0))
        return {
            "input": float(os.environ.get(f"SPRINTZERO_{prefix}_INPUT_PRICE", di)),
            "output": float(os.environ.get(f"SPRINTZERO_{prefix}_OUTPUT_PRICE", do)),
        }

    raw = {
        "providers": {
            "default": {
                "base_url": os.environ.get("SPRINTZERO_BASE_URL", "https://api.openai.com/v1"),
                "api_key": os.environ.get("SPRINTZERO_API_KEY") or os.environ.get("OPENAI_API_KEY") or "",
            }
        },
        "tiers": [
            {"name": "small", "model": small, "provider": "default", "price": price(small, "SMALL")},
            {"name": "frontier", "model": frontier, "provider": "default", "price": price(frontier, "FRONTIER")},
        ],
        "routing": {"mode": os.environ.get("SPRINTZERO_MODE", "direct")},
    }
    return from_dict(raw, source="environment")


def find_config_path(explicit: Optional[str] = None) -> Optional[Path]:
    candidates = [explicit, os.environ.get(CONFIG_ENV), "sprintzero.yaml", "sprintzero.yml", str(HOME / "config.yaml")]
    for c in candidates:
        if c and Path(c).expanduser().is_file():
            return Path(c).expanduser()
    if explicit:
        raise ConfigError(f"config file not found: {explicit}")
    return None


def load_config(path: Optional[str] = None) -> Config:
    p = find_config_path(path)
    if p is None:
        return from_env()
    with open(p, encoding="utf-8") as fh:
        return from_dict(yaml.safe_load(fh) or {}, source=str(p))


TEMPLATE = """\
# SprintZero configuration. Docs: https://app.sprintzero.space/quickstart/
# ${VAR} reads an environment variable; ${VAR:-default} supplies a default.

providers:
  openai:
    base_url: https://api.openai.com/v1
    api_key: ${OPENAI_API_KEY}
  # Any OpenAI-compatible endpoint works: a gateway, vLLM, Ollama, Groq, Together...
  # local:
  #   base_url: http://localhost:11434/v1
  #   api_key: ""          # empty: forward the caller's Authorization header

# Tiers, cheapest first. The router picks one per request.
# Prices are USD per million tokens. Check your provider's current pricing.
tiers:
  - name: small
    model: gpt-4o-mini
    provider: openai
    price: { input: 0.15, output: 0.60 }
  - name: frontier
    model: gpt-4o
    provider: openai
    price: { input: 2.50, output: 10.00 }
    # fallbacks:            # tried in order on 429, 5xx or timeouts
    #   - { provider: local, model: llama3.1:70b }

routing:
  mode: direct              # direct | cascade
  thresholds: [0.2]         # one boundary per pair of tiers; tune with `sprintzero tune`
  weights: { length: 0.20, tools: 0.15, code: 0.25, reasoning: 0.20, tier: 0.15, turns: 0.05 }
  tier_header: x-sprintzero-tier
  customer_tiers: { free: 0.0, pro: 0.5, enterprise: 1.0 }

cascade:
  judge: null               # optionally a tier name that grades cheap answers 1-10
  judge_bar: 7
  check_refusals: true

shadow: false               # serve the top tier, also call the routed tier, and log the diff

server:
  host: 127.0.0.1
  port: 8080
  api_keys: []              # require one of these bearer tokens from clients
  admin_token: null         # required for remote pin/unpin when set

storage:
  path: ~/.sprintzero/sprintzero.db
"""
