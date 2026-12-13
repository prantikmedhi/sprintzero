"""SQLite trace table and router state (the pin / kill switch). Safe to share between processes."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA = """
CREATE TABLE IF NOT EXISTS traces (
  id TEXT PRIMARY KEY,
  ts REAL NOT NULL,
  request_model TEXT,
  decision TEXT,
  tier TEXT,
  model TEXT,
  provider TEXT,
  score REAL,
  features TEXT,
  escalated INTEGER DEFAULT 0,
  escalation_reason TEXT,
  stream INTEGER DEFAULT 0,
  status INTEGER,
  prompt_tokens INTEGER,
  completion_tokens INTEGER,
  cost_usd REAL,
  baseline_cost_usd REAL,
  latency_ms REAL,
  routing_ms REAL,
  error TEXT,
  shadow_tier TEXT,
  shadow_model TEXT,
  shadow_similarity REAL,
  shadow_cost_usd REAL
);
CREATE INDEX IF NOT EXISTS traces_ts ON traces(ts);
CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT, updated REAL);
"""

COLUMNS = [
    "id", "ts", "request_model", "decision", "tier", "model", "provider", "score", "features", "escalated",
    "escalation_reason", "stream", "status", "prompt_tokens", "completion_tokens", "cost_usd", "baseline_cost_usd",
    "latency_ms", "routing_ms", "error", "shadow_tier", "shadow_model", "shadow_similarity", "shadow_cost_usd",
]


class Store:
    def __init__(self, path: Path | str):
        self.path = Path(path) if str(path) != ":memory:" else path
        if isinstance(self.path, Path):
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(self.path), check_same_thread=False, timeout=10)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            if isinstance(self.path, Path):
                self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.executescript(SCHEMA)
            self._conn.commit()
        self._pin_cache: tuple[float, Optional[str]] = (float("-inf"), None)

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # ── traces ──
    def record(self, row: Dict[str, Any]) -> None:
        data = {c: row.get(c) for c in COLUMNS}
        if isinstance(data["features"], (dict, list)):
            data["features"] = json.dumps(data["features"])
        for b in ("escalated", "stream"):
            data[b] = int(bool(data[b]))
        cols = ",".join(COLUMNS)
        qs = ",".join("?" for _ in COLUMNS)
        with self._lock:
            self._conn.execute(f"INSERT OR REPLACE INTO traces ({cols}) VALUES ({qs})", [data[c] for c in COLUMNS])
            self._conn.commit()

    def recent(self, n: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM traces ORDER BY ts DESC LIMIT ?", (n,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["features"] = json.loads(d["features"]) if d["features"] else {}
            except ValueError:
                pass
            out.append(d)
        return out

    def stats(self, since: Optional[float] = None) -> Dict[str, Any]:
        where, args = ("WHERE ts >= ?", (since,)) if since else ("", ())
        with self._lock:
            tot = self._conn.execute(
                f"""SELECT COUNT(*) n, COALESCE(SUM(cost_usd),0) cost, COALESCE(SUM(baseline_cost_usd),0) base,
                    COALESCE(SUM(escalated),0) esc, COALESCE(AVG(routing_ms),0) rms,
                    COALESCE(SUM(CASE WHEN status >= 400 THEN 1 ELSE 0 END),0) errors,
                    COALESCE(SUM(prompt_tokens),0) pt, COALESCE(SUM(completion_tokens),0) ct
                    FROM traces {where}""",
                args,
            ).fetchone()
            by = self._conn.execute(
                f"SELECT tier, COUNT(*) n, COALESCE(SUM(cost_usd),0) cost FROM traces {where} GROUP BY tier ORDER BY n DESC",
                args,
            ).fetchall()
            rms = self._conn.execute(
                f"SELECT routing_ms FROM traces {where} {'AND' if where else 'WHERE'} routing_ms IS NOT NULL ORDER BY routing_ms",
                args,
            ).fetchall()
            sh = self._conn.execute(
                f"SELECT COUNT(*) n, AVG(shadow_similarity) sim FROM traces {where} {'AND' if where else 'WHERE'} shadow_similarity IS NOT NULL",
                args,
            ).fetchone()
        n = tot["n"]
        vals = [r[0] for r in rms]
        p = lambda q: round(vals[min(len(vals) - 1, int(q * len(vals)))], 3) if vals else 0.0  # noqa: E731
        saved = tot["base"] - tot["cost"]
        return {
            "requests": n,
            "cost_usd": round(tot["cost"], 6),
            "baseline_cost_usd": round(tot["base"], 6),
            "saved_usd": round(saved, 6),
            "saved_pct": round(100 * saved / tot["base"], 2) if tot["base"] > 0 else 0.0,
            "escalations": tot["esc"],
            "escalation_rate": round(tot["esc"] / n, 4) if n else 0.0,
            "errors": tot["errors"],
            "prompt_tokens": tot["pt"],
            "completion_tokens": tot["ct"],
            "routing_ms_p50": p(0.5),
            "routing_ms_p99": p(0.99),
            "by_tier": {r["tier"] or "?": {"requests": r["n"], "cost_usd": round(r["cost"], 6)} for r in by},
            "shadow": {"compared": sh["n"], "mean_similarity": round(sh["sim"], 4) if sh["sim"] is not None else None},
        }

    # ── state ──
    def get_state(self, key: str) -> Optional[str]:
        with self._lock:
            r = self._conn.execute("SELECT value FROM state WHERE key = ?", (key,)).fetchone()
        return r[0] if r else None

    def set_state(self, key: str, value: Optional[str]) -> None:
        with self._lock:
            if value is None:
                self._conn.execute("DELETE FROM state WHERE key = ?", (key,))
            else:
                self._conn.execute(
                    "INSERT INTO state(key, value, updated) VALUES (?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated=excluded.updated",
                    (key, value, time.time()),
                )
            self._conn.commit()
        self._pin_cache = (float("-inf"), None)

    def pinned(self, ttl: float = 1.0) -> Optional[str]:
        """The pinned tier, re-read at most once a second so `sprintzero pin` applies without a restart."""
        at, val = self._pin_cache
        now = time.monotonic()
        if now - at < ttl:
            return val
        val = self.get_state("pin")
        self._pin_cache = (now, val)
        return val
