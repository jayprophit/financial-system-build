"""Strategy registry, per-strategy promotion stages and backtest runs."""

from __future__ import annotations

import json
import threading
from typing import List

from .db import PROMOTION_STAGES
from .store_audit import ApiError, audit, iso_now
from .yieldcalc import dca_backtest

_LOCK = threading.RLock()

KINDS = ("dca", "rebalance", "grid", "manual")
DEFAULT_PARAMS = {
    "dca": {"symbol": "BTC", "daily_minor": 100, "days": 90, "fee_bps": 10},
    "rebalance": {"symbol": "VWRL", "daily_minor": 500, "days": 180, "fee_bps": 10},
    "grid": {"symbol": "ETH", "daily_minor": 200, "days": 60, "fee_bps": 10},
    "manual": {"symbol": "SPY", "daily_minor": 100, "days": 30, "fee_bps": 10},
}


class StrategyService:
    def __init__(self, conn):
        self.conn = conn

    def _row(self, row) -> dict:
        d = dict(row)
        d["params"] = json.loads(d.pop("params_json") or "{}")
        stages = [dict(r) for r in self.conn.execute(
            "SELECT stage, position, completed, updated_by, updated_at FROM strategy_stages WHERE strategy_id = ? ORDER BY position",
            (d["id"],))]
        d["stages"] = stages
        d["promotion_complete"] = all(s["completed"] for s in stages)
        return d

    def create(self, session: dict, name: str, kind: str, params: dict | None = None) -> dict:
        name = str(name or "").strip()
        if not (2 <= len(name) <= 60):
            raise ApiError(422, "invalid_name", "strategy name must be 2-60 characters")
        kind = str(kind or "dca").strip().lower()
        if kind not in KINDS:
            raise ApiError(422, "invalid_kind", "kind must be one of " + ", ".join(KINDS))
        params = dict(DEFAULT_PARAMS[kind], **(params if isinstance(params, dict) else {}))
        now = iso_now()
        with _LOCK:
            try:
                cur = self.conn.execute(
                    "INSERT INTO strategies(name, kind, params_json, status, created_by, created_at, updated_at) VALUES (?,?,?,?,?,?,?)",
                    (name, kind, json.dumps(params, sort_keys=True), "research", session["email"], now, now))
            except Exception as exc:
                raise ApiError(409, "strategy_exists", f"strategy '{name}' already exists") from exc
            sid = int(cur.lastrowid)
            for i, stage in enumerate(PROMOTION_STAGES):
                self.conn.execute(
                    "INSERT INTO strategy_stages(strategy_id, stage, position, completed) VALUES (?,?,?,0)",
                    (sid, stage, i))
            audit(self.conn, session["email"], "strategy.created", {"strategy_id": sid, "name": name, "kind": kind})
        return self.get(sid)

    def list(self) -> List[dict]:
        return [self._row(r) for r in self.conn.execute("SELECT * FROM strategies ORDER BY id")]

    def get(self, sid: int) -> dict:
        row = self.conn.execute("SELECT * FROM strategies WHERE id = ?", (sid,)).fetchone()
        if not row:
            raise ApiError(404, "strategy_not_found", f"strategy {sid} does not exist")
        return self._row(row)

    def set_stage(self, session: dict, sid: int, stage: str, completed: bool) -> dict:
        if not session or session.get("role") != "admin":
            raise ApiError(403, "admin_required", "only an administrator may change strategy promotion stages")
        if stage not in PROMOTION_STAGES:
            raise ApiError(422, "invalid_stage", "stage must be one of " + ", ".join(PROMOTION_STAGES))
        self.get(sid)
        with _LOCK:
            prev = self.conn.execute("SELECT completed FROM strategy_stages WHERE strategy_id = ? AND stage = ?", (sid, stage)).fetchone()
            self.conn.execute(
                "UPDATE strategy_stages SET completed = ?, updated_by = ?, updated_at = ? WHERE strategy_id = ? AND stage = ?",
                (1 if completed else 0, session["email"], iso_now(), sid, stage))
            complete = all(r["completed"] for r in self.conn.execute("SELECT completed FROM strategy_stages WHERE strategy_id = ?", (sid,)))
            status = "approved" if complete else ("paper" if self._stage_done(sid, "paper") else ("backtested" if self._stage_done(sid, "backtest") else "research"))
            self.conn.execute("UPDATE strategies SET status = ?, updated_at = ? WHERE id = ?", (status, iso_now(), sid))
            audit(self.conn, session["email"], "strategy.stage_changed",
                  {"strategy_id": sid, "stage": stage, "previous": bool(prev["completed"]) if prev else None, "completed": bool(completed)})
        return self.get(sid)

    def _stage_done(self, sid: int, stage: str) -> bool:
        row = self.conn.execute("SELECT completed FROM strategy_stages WHERE strategy_id = ? AND stage = ?", (sid, stage)).fetchone()
        return bool(row and row["completed"])

    def update_params(self, session: dict, sid: int, params: dict) -> dict:
        if not session or session.get("role") not in ("trader", "admin"):
            raise ApiError(403, "forbidden", "traders or administrators may edit strategy parameters")
        if not isinstance(params, dict):
            raise ApiError(422, "invalid_params", "params must be an object")
        current = self.get(sid)
        merged = dict(current["params"], **params)
        self.conn.execute("UPDATE strategies SET params_json = ?, updated_at = ? WHERE id = ?",
                          (json.dumps(merged, sort_keys=True), iso_now(), sid))
        audit(self.conn, session["email"], "strategy.params_updated", {"strategy_id": sid})
        return self.get(sid)

    def backtest(self, session: dict, sid: int, overrides: dict | None = None) -> dict:
        strat = self.get(sid)
        params = dict(strat["params"], **(overrides if isinstance(overrides, dict) else {}))
        symbol = str(params.get("symbol", "BTC")).upper()
        daily = params.get("daily_minor", 100)
        days = params.get("days", 90)
        fee_bps = params.get("fee_bps", 10)
        if isinstance(daily, bool) or not isinstance(daily, int):
            raise ApiError(422, "invalid_daily", "daily_minor must be an integer")
        if isinstance(days, bool) or not isinstance(days, int):
            raise ApiError(422, "invalid_days", "days must be an integer")
        result = dca_backtest(self.conn, symbol, daily, days, fee_bps)
        result["strategy_id"] = sid
        result["strategy_name"] = strat["name"]
        cur = self.conn.execute(
            "INSERT INTO backtest_runs(strategy_id, symbol, params_json, metrics_json, created_by, created_at) VALUES (?,?,?,?,?,?)",
            (sid, symbol, json.dumps(params, sort_keys=True), json.dumps(result, sort_keys=True), session["email"], iso_now()))
        if result["final_value_minor"] > 0 and not self._stage_done(sid, "backtest"):
            self.conn.execute("UPDATE strategy_stages SET completed = 1, updated_by = ?, updated_at = ? WHERE strategy_id = ? AND stage = 'backtest'",
                              (session["email"], iso_now(), sid))
            self.conn.execute("UPDATE strategies SET status = 'backtested', updated_at = ? WHERE id = ? AND status = 'research'", (iso_now(), sid))
        audit(self.conn, session["email"], "strategy.backtested",
              {"strategy_id": sid, "backtest_id": int(cur.lastrowid), "symbol": symbol, "days": days, "simulated": True})
        result["backtest_id"] = int(cur.lastrowid)
        return result

    def backtests(self, sid: int | None = None) -> List[dict]:
        rows = self.conn.execute(
            "SELECT * FROM backtest_runs" + (" WHERE strategy_id = ?" if sid is not None else "") + " ORDER BY id DESC LIMIT 50",
            ((sid,) if sid is not None else ()))
        out = []
        for r in rows:
            d = dict(r)
            d["params"] = json.loads(d.pop("params_json") or "{}")
            d["metrics"] = json.loads(d.pop("metrics_json") or "{}")
            out.append(d)
        return out
