"""Server-rendered dashboard at GET /. No external assets, so it works offline and behind firewalls."""

from __future__ import annotations

import html
import time
from typing import Any, Dict, List, Mapping, Optional

from .config import Config

MARK = (
    '<svg viewBox="0 0 120 120" width="30" height="30" aria-hidden="true"><g fill="none" stroke-width="12" '
    'stroke-linecap="round" stroke-linejoin="round"><path d="M92.8 56 A33 33 0 0 1 45.3 89.5" stroke="#07080B"/>'
    '<path d="M27.7 66.5 A33 33 0 0 1 77 31.7" stroke="#07080B"/><path d="M10 80 H36 L62 42 H110" stroke="#1766C4"/></g></svg>'
)

CSS = """
:root{--bg:#fff;--paper:#f1f4f7;--ink:#07080b;--ink2:#2b313a;--muted:#59616c;--line:#dde3ea;--route:#1766c4;--soft:#6fb5fc;--warn:#a35200;--bad:#c22c2c}
*{box-sizing:border-box;min-width:0}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
.w{width:min(100% - 32px,1200px);margin:0 auto}header{border-bottom:1px solid var(--line)}header .w{display:flex;align-items:center;gap:12px;height:64px}
.brand{display:flex;align-items:center;gap:10px;font-weight:700;font-size:20px;letter-spacing:-.04em}.brand b{color:var(--route)}
.meta{margin-left:auto;color:var(--muted);font:13px ui-monospace,SFMono-Regular,Menlo,monospace}
h1{font-size:clamp(28px,4vw,44px);letter-spacing:-.04em;line-height:1.05;margin:36px 0 6px}p.sub{color:var(--muted);margin:0 0 28px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin-bottom:24px}
.k{background:var(--paper);border-radius:16px;padding:18px}.k span{display:block;color:var(--muted);font-size:13px}.k b{font-size:30px;letter-spacing:-.04em}
.k.hi{background:var(--ink);color:#fff}.k.hi span{color:#9aa4b2}.k.hi b{color:var(--soft)}
.pin{display:inline-flex;gap:8px;align-items:center;padding:6px 12px;border-radius:999px;background:#fff4e5;color:var(--warn);font-weight:600;font-size:13px}
.tiers{display:grid;gap:10px;margin:0 0 28px}.tr{display:grid;grid-template-columns:140px 1fr 110px;gap:12px;align-items:center}
.bar{height:12px;border-radius:12px;background:var(--paper);overflow:hidden}.bar i{display:block;height:100%;background:var(--route)}
.scroll{overflow-x:auto;border:1px solid var(--line);border-radius:16px}table{width:100%;border-collapse:collapse;font-size:13.5px}
th,td{text-align:left;padding:10px 14px;border-bottom:1px solid var(--line);white-space:nowrap}th{background:var(--paper);color:var(--muted);font-weight:500;font:12px ui-monospace,Menlo,monospace}
td.n{text-align:right;font-family:ui-monospace,Menlo,monospace}tr:last-child td{border-bottom:0}
.p{display:inline-block;padding:2px 9px;border-radius:999px;font-size:12px;font-weight:600;background:#e9f3ff;color:var(--route)}.p.top{background:var(--ink);color:#fff}.p.esc{background:#fff4e5;color:var(--warn)}.p.err{background:#fde8e8;color:var(--bad)}
.empty{padding:40px;text-align:center;color:var(--muted);background:var(--paper);border-radius:16px}footer{color:var(--muted);font-size:13px;padding:28px 0 40px}
code{font:13px ui-monospace,Menlo,monospace;background:var(--paper);padding:1px 6px;border-radius:6px}
"""


def _e(v: Any) -> str:
    return html.escape("" if v is None else str(v))


def _usd(v: Optional[float]) -> str:
    if v is None:
        return "—"
    return f"${v:,.2f}" if abs(v) >= 1 else f"${v:.4f}"


def render(cfg: Config, stats: Mapping[str, Any], recent: List[Dict[str, Any]], pinned: Optional[str], version: str, now: float) -> str:
    top = cfg.top.name
    n = stats["requests"]
    tiers_html = ""
    for t in cfg.tiers:
        row = stats["by_tier"].get(t.name, {"requests": 0, "cost_usd": 0})
        pct = 100 * row["requests"] / n if n else 0
        tiers_html += (
            f'<div class="tr"><span><b>{_e(t.name)}</b> <span style="color:var(--muted)">{_e(t.model)}</span></span>'
            f'<div class="bar"><i style="width:{pct:.1f}%;background:{"var(--ink)" if t.name == top else "var(--route)"}"></i></div>'
            f'<span style="text-align:right;font-family:ui-monospace,Menlo,monospace">{row["requests"]} · {pct:.0f}%</span></div>'
        )
    rows = ""
    for r in recent:
        status = r.get("status") or 0
        cls = "err" if status >= 400 else ("esc" if r.get("escalated") else ("top" if r.get("tier") == top else ""))
        label = f'{r.get("tier")}{" ↑" if r.get("escalated") else ""}'
        rows += (
            f"<tr><td>{time.strftime('%H:%M:%S', time.localtime(r['ts']))}</td><td>{_e(r.get('decision'))}</td>"
            f"<td class=n>{(r.get('score') or 0):.3f}</td><td><span class='p {cls}'>{_e(label)}</span></td><td>{_e(r.get('model'))}</td>"
            f"<td class=n>{_e(r.get('prompt_tokens'))} / {_e(r.get('completion_tokens'))}</td><td class=n>{_usd(r.get('cost_usd'))}</td>"
            f"<td class=n>{_usd(r.get('baseline_cost_usd'))}</td><td class=n>{(r.get('routing_ms') or 0):.2f} ms</td>"
            f"<td class=n>{_e(status)}</td><td>{_e(r.get('escalation_reason') or '')}"
            f"{(' sim ' + format(r['shadow_similarity'], '.2f')) if r.get('shadow_similarity') is not None else ''}</td></tr>"
        )
    table = (
        f'<div class="scroll"><table><thead><tr><th>time</th><th>decision</th><th>score</th><th>tier</th><th>model</th>'
        f'<th>tokens in/out</th><th>cost</th><th>all-{_e(top)}</th><th>routing</th><th>status</th><th>note</th></tr></thead><tbody>{rows}</tbody></table></div>'
        if recent else '<div class="empty">No requests yet. Point a client at <code>/v1</code> with <code>model="auto"</code>.</div>'
    )
    pin_html = f'<span class="pin">Pinned to {_e(pinned)} — run <code>sprintzero unpin</code> to resume routing</span>' if pinned else ""
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SprintZero router</title><meta http-equiv="refresh" content="10"><style>{CSS}</style></head><body>
<header><div class="w"><span class="brand">{MARK}<span>sprint<b>zero</b></span></span><span class="meta">v{_e(version)} · {_e(cfg.routing.mode)}{' · shadow' if cfg.shadow else ''} · {_e(cfg.source or '')}</span></div></header>
<main class="w"><h1>{_usd(stats['saved_usd'])} saved</h1><p class="sub">{stats['saved_pct']}% below sending everything to <b>{_e(top)}</b>, over {n} request{'s' if n != 1 else ''}. {pin_html}</p>
<div class="kpis"><div class="k hi"><span>Spend</span><b>{_usd(stats['cost_usd'])}</b></div><div class="k"><span>All-{_e(top)} spend</span><b>{_usd(stats['baseline_cost_usd'])}</b></div>
<div class="k"><span>Escalation rate</span><b>{100 * stats['escalation_rate']:.1f}%</b></div><div class="k"><span>Routing p50 / p99</span><b>{stats['routing_ms_p50']:.2f} / {stats['routing_ms_p99']:.2f} ms</b></div>
<div class="k"><span>Errors</span><b>{stats['errors']}</b></div></div>
<div class="tiers">{tiers_html}</div>{table}</main>
<footer class="w">Refreshes every 10 s · JSON at <code>/v1/sprintzero/stats</code> and <code>/v1/sprintzero/traces</code></footer></body></html>"""
