"""`sprintzero` command line."""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import List, Optional

from . import __version__
from .config import TEMPLATE, ConfigError, load_config
from .features import extract
from .scorer import contributions, pick, score
from .store import Store


def _cfg(args):
    cfg = load_config(getattr(args, "config", None))
    if getattr(args, "db", None):
        cfg.db_path = Path(args.db).expanduser()
    return cfg


def _usd(v: float) -> str:
    return f"${v:,.2f}" if abs(v) >= 1 else f"${v:.4f}"


def cmd_init(args) -> int:
    p = Path(args.path)
    if p.exists() and not args.force:
        print(f"{p} already exists (use --force to overwrite)", file=sys.stderr)
        return 1
    p.write_text(TEMPLATE, encoding="utf-8")
    print(f"wrote {p}\nnext: export OPENAI_API_KEY=... && sprintzero serve")
    return 0


def cmd_serve(args) -> int:
    import uvicorn

    from .server import create_app

    cfg = _cfg(args)
    if args.mode:
        cfg.routing.mode = args.mode
    if args.shadow:
        cfg.shadow = True
    host = args.host or cfg.server.host
    port = args.port or cfg.server.port
    logging.basicConfig(level=logging.INFO if not args.quiet else logging.WARNING, format="%(asctime)s %(levelname)s %(message)s")
    missing = [p.name for p in cfg.providers.values() if not p.api_key]
    tiers = ", ".join(f"{t.name}={t.model}" for t in cfg.tiers)
    print(f"sprintzero {__version__} · config: {cfg.source} · mode: {cfg.routing.mode}{' · shadow' if cfg.shadow else ''}")
    print(f"tiers: {tiers} · thresholds: {cfg.routing.thresholds}")
    if missing:
        print(f"note: no API key for provider(s) {missing}; the caller's Authorization header is forwarded")
    print(f"→ listening on http://{host}:{port}/v1   dashboard: http://{host}:{port}/")
    uvicorn.run(create_app(cfg), host=host, port=port, log_level="warning", access_log=False)
    return 0


def cmd_replay(args) -> int:
    from .replay import replay

    cfg = _cfg(args)
    r = replay(cfg, args.file, escalation_rate=args.escalation_rate, default_output_tokens=args.output_tokens)
    if args.json:
        print(json.dumps(r.as_dict(), indent=2))
        return 0
    top = cfg.top.name
    print(f"replayed {r.requests} requests from {args.file}" + (f" ({r.skipped} skipped)" if r.skipped else ""))
    for name, n in r.by_tier.items():
        pct = 100 * n / r.requests if r.requests else 0
        print(f"  {name:<14} {n:>8}  {pct:5.1f}%  {'█' * int(pct / 2.5)}")
    print(f"  all-{top:<10} {_usd(r.baseline_usd):>12}")
    print(f"  routed         {_usd(r.routed_usd):>12}" + (f"  + {_usd(r.escalation_usd)} escalations at {args.escalation_rate:.0%}" if r.escalation_usd else ""))
    print(f"  saved          {_usd(r.saved_usd):>12}  ({r.saved_pct:.1f}%)")
    if r.estimated_outputs:
        print(f"  note: output tokens estimated for {r.estimated_outputs} request(s) without a logged response")
    return 0


def cmd_tune(args) -> int:
    import yaml

    from .tune import tune

    cfg = _cfg(args)
    res = tune(cfg, args.eval, target_recall=args.recall)
    names = [t.name for t in cfg.tiers]
    print(f"tuned on {res.n} labelled prompts · target recall {args.recall:.0%}")
    print(f"  thresholds   {res.previous} → {res.thresholds}")
    print(f"  recall       {res.recall:.1%}   accuracy {res.accuracy:.1%}")
    print(f"  under-routed {res.under_routed:.1%}   over-routed {res.over_routed:.1%}   kept below {names[-1]}: {res.savings_share:.1%}")
    print("  confusion (rows = label, columns = routed):")
    print("    " + "".join(f"{n:>12}" for n in [""] + names))
    for lab in names:
        print("    " + f"{lab:>12}" + "".join(f"{res.confusion[lab][g]:>12}" for g in names))
    if args.write:
        if not cfg.source or not Path(cfg.source).is_file():
            print("no config file to write to; run `sprintzero init` first", file=sys.stderr)
            return 1
        raw = yaml.safe_load(Path(cfg.source).read_text(encoding="utf-8")) or {}
        raw.setdefault("routing", {})["thresholds"] = res.thresholds
        Path(cfg.source).write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf-8")
        print(f"wrote thresholds to {cfg.source} (comments in that file were not preserved)")
    else:
        print("  run again with --write to save these thresholds")
    return 0


def _remote(args, path: str, payload: Optional[dict] = None):
    import httpx

    headers = {"authorization": f"Bearer {args.admin_token}"} if args.admin_token else {}
    r = httpx.post(args.url.rstrip("/") + path, json=payload or {}, headers=headers, timeout=10)
    r.raise_for_status()
    return r.json()


def cmd_pin(args) -> int:
    cfg = _cfg(args)
    if not cfg.tier(args.tier):
        print(f"unknown tier '{args.tier}'; tiers: {[t.name for t in cfg.tiers]}", file=sys.stderr)
        return 1
    if args.url:
        _remote(args, "/v1/sprintzero/pin", {"tier": args.tier})
    else:
        Store(cfg.db_path).set_state("pin", args.tier)
    print(f"pinned: all auto traffic now goes to '{args.tier}' (takes effect within a second). `sprintzero unpin` to resume routing.")
    return 0


def cmd_unpin(args) -> int:
    cfg = _cfg(args)
    if args.url:
        _remote(args, "/v1/sprintzero/unpin")
    else:
        Store(cfg.db_path).set_state("pin", None)
    print("unpinned: routing resumed")
    return 0


def cmd_stats(args) -> int:
    cfg = _cfg(args)
    since = time.time() - args.hours * 3600 if args.hours else None
    s = Store(cfg.db_path).stats(since)
    if args.json:
        print(json.dumps(s, indent=2))
        return 0
    pin = Store(cfg.db_path).get_state("pin")
    print(f"requests {s['requests']} · spend {_usd(s['cost_usd'])} · all-{cfg.top.name} {_usd(s['baseline_cost_usd'])} · saved {_usd(s['saved_usd'])} ({s['saved_pct']}%)")
    print(f"escalations {s['escalations']} ({s['escalation_rate']:.1%}) · errors {s['errors']} · routing p50 {s['routing_ms_p50']} ms, p99 {s['routing_ms_p99']} ms" + (f" · PINNED to {pin}" if pin else ""))
    for name, row in s["by_tier"].items():
        print(f"  {name:<14} {row['requests']:>8}  {_usd(row['cost_usd'])}")
    return 0


def cmd_traces(args) -> int:
    cfg = _cfg(args)
    rows = Store(cfg.db_path).recent(args.n)
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    for r in reversed(rows):
        t = time.strftime("%H:%M:%S", time.localtime(r["ts"]))
        cost = "-" if r["cost_usd"] is None else f"{r['cost_usd']:.6f}"
        print(f"{t} {r['decision']:<7} score={r['score'] or 0:.3f} tier={r['tier']:<10} model={r['model']} tokens={r['prompt_tokens']}/{r['completion_tokens']} cost={cost} status={r['status']}" + (f" escalated({r['escalation_reason']})" if r["escalated"] else ""))
    return 0


def cmd_score(args) -> int:
    cfg = _cfg(args)
    text = args.text if args.text != "-" else sys.stdin.read()
    body = {"messages": [{"role": "user", "content": text}]}
    if args.tools:
        body["tools"] = [{"type": "function", "function": {"name": f"tool{i}", "parameters": {}}} for i in range(args.tools)]
    feats = extract(body, {cfg.routing.tier_header: args.customer_tier} if args.customer_tier else {}, cfg.routing)
    s = score(feats, cfg.routing.weights)
    tier = cfg.tiers[pick(s, cfg.routing.thresholds)] if len(cfg.tiers) > 1 else cfg.tiers[0]
    for k, v in contributions(feats, cfg.routing.weights).items():
        print(f"  {k:<10} {feats.get(k, 0):.3f}  → {v:.3f}")
    print(f"score {s:.3f} → {tier.name} ({tier.model})   thresholds {cfg.routing.thresholds}")
    return 0


def cmd_config(args) -> int:
    cfg = _cfg(args)
    print(f"source: {cfg.source}\ndb: {cfg.db_path}\nmode: {cfg.routing.mode}  shadow: {cfg.shadow}")
    for t in cfg.tiers:
        fb = f"  fallbacks: {[f'{f.provider}/{f.model}' for f in t.fallbacks]}" if t.fallbacks else ""
        print(f"  tier {t.name}: {t.provider}/{t.model}  ${t.price.input}/${t.price.output} per Mtok{fb}")
    print(f"thresholds: {cfg.routing.thresholds}\nweights: {cfg.routing.weights}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="sprintzero", description="The open-source LLM router: each request goes to the cheapest model that can answer it.")
    p.add_argument("--version", action="version", version=f"sprintzero {__version__}")
    sub = p.add_subparsers(dest="cmd", metavar="command")

    def add(name, fn, help_):
        sp = sub.add_parser(name, help=help_, description=help_)
        sp.add_argument("--config", "-c", help="path to sprintzero.yaml (default: ./sprintzero.yaml, $SPRINTZERO_CONFIG, ~/.sprintzero/config.yaml, or environment)")
        sp.add_argument("--db", help="trace database path (overrides config)")
        sp.set_defaults(fn=fn)
        return sp

    sp = sub.add_parser("init", help="write a commented sprintzero.yaml")
    sp.add_argument("path", nargs="?", default="sprintzero.yaml")
    sp.add_argument("--force", action="store_true")
    sp.set_defaults(fn=cmd_init)

    sp = add("serve", cmd_serve, "run the OpenAI-compatible router")
    sp.add_argument("--host")
    sp.add_argument("--port", type=int)
    sp.add_argument("--mode", choices=["direct", "cascade"])
    sp.add_argument("--shadow", action="store_true", help="serve the top tier, also call the routed tier, log the diff")
    sp.add_argument("--quiet", "-q", action="store_true")

    sp = add("replay", cmd_replay, "price a JSONL file of logged requests both ways; no traffic is sent")
    sp.add_argument("file")
    sp.add_argument("--escalation-rate", type=float, default=0.0, help="assumed cascade escalation rate, 0-1")
    sp.add_argument("--output-tokens", type=int, default=300, help="output tokens to assume when a line has no response")
    sp.add_argument("--json", action="store_true")

    sp = add("tune", cmd_tune, "fit thresholds to a labelled eval set (JSONL with messages and label)")
    sp.add_argument("--eval", required=True)
    sp.add_argument("--recall", type=float, default=0.95, help="share of hard prompts that must reach a strong enough tier")
    sp.add_argument("--write", action="store_true", help="save thresholds into the config file")

    for name, fn, h in (("pin", cmd_pin, "kill switch: send all auto traffic to one tier"), ("unpin", cmd_unpin, "resume routing")):
        sp = add(name, fn, h)
        if name == "pin":
            sp.add_argument("tier")
        sp.add_argument("--url", help="pin a remote router, e.g. http://router:8080")
        sp.add_argument("--admin-token", default=os.environ.get("SPRINTZERO_ADMIN_TOKEN"))

    sp = add("stats", cmd_stats, "spend, savings and escalations from the trace table")
    sp.add_argument("--hours", type=float)
    sp.add_argument("--json", action="store_true")

    sp = add("traces", cmd_traces, "show recent requests")
    sp.add_argument("-n", type=int, default=20)
    sp.add_argument("--json", action="store_true")

    sp = add("score", cmd_score, "score a prompt and show which tier it would get")
    sp.add_argument("text", help="prompt text, or - for stdin")
    sp.add_argument("--tools", type=int, default=0)
    sp.add_argument("--customer-tier")

    add("config", cmd_config, "show the resolved configuration")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "fn", None):
        parser.print_help()
        return 0
    try:
        return int(args.fn(args) or 0)
    except ConfigError as e:
        print(f"config error: {e}", file=sys.stderr)
        return 2
    except (ValueError, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
