"""Deterministic risk engine (FIN-0002). Pure functions over database state; no AI,
no randomness, no external calls. Every order passes through evaluate_order."""

from __future__ import annotations

from typing import Dict, List, Tuple

from .store_audit import iso_now


def _limit(conn, scope: str, key: str) -> int:
    row = conn.execute("SELECT value_minor FROM risk_limits WHERE scope = ? AND key = ?", (scope, key)).fetchone()
    return int(row["value_minor"]) if row else 0


def get_limits(conn) -> List[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM risk_limits ORDER BY scope, key")]


def _state(conn, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM system_state WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def _set_state(conn, key: str, value: str) -> None:
    conn.execute("INSERT INTO system_state(key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                 (key, str(value)))


class RiskEngine:
    def __init__(self, conn):
        self.conn = conn

    # -------------------------------------------------------------- snapshot
    def risk_status(self, base_currency: str = "GBP") -> dict:
        pos = [dict(r) for r in self.conn.execute("SELECT * FROM positions ORDER BY symbol")]
        cash_row = self.conn.execute(
            "SELECT COALESCE(SUM(CASE WHEN p.direction='debit' THEN p.amount_minor ELSE -p.amount_minor END),0) AS bal "
            "FROM postings p JOIN accounts a ON a.id = p.account_id WHERE a.code = '1000'"
        ).fetchone()
        cash = int(cash_row["bal"]) if cash_row else 0
        positions_value = 0
        from .marketdata import SimulatedMarketData
        market = SimulatedMarketData(self.conn)
        for p in pos:
            try:
                price = market.get_ticker(p["symbol"])["price_minor"]
            except Exception:  # noqa: BLE001
                price = p["avg_cost_minor"]
            positions_value += int(round(p["qty"] * price))
        equity = cash + positions_value
        today = iso_now()[:10]
        # realised P&L today = today's postings to income/expense P&L accounts (4000 gains, 5100 losses)
        realised_today = 0
        for row in self.conn.execute(
            "SELECT p.direction, p.amount_minor FROM postings p JOIN accounts a ON a.id = p.account_id "
            "JOIN journal_entries j ON j.id = p.entry_id WHERE a.code IN ('4000','5100') AND substr(j.created_at,1,10)=?",
            (today,)
        ):
            realised_today += row["amount_minor"] if row["direction"] == "credit" else -row["amount_minor"]
        limits = {f"{r['scope']}:{r['key']}": r["value_minor"] for r in get_limits(self.conn)}
        open_orders = self.conn.execute("SELECT COUNT(*) AS c FROM orders WHERE status IN ('accepted','proposed')").fetchone()["c"]
        try:
            peak = int(_state(self.conn, "peak_equity_minor", "0") or 0)
        except ValueError:
            peak = 0
        if equity > peak:
            peak = equity
            _set_state(self.conn, "peak_equity_minor", str(peak))
        drawdown_pct = round((peak - equity) / peak * 100.0, 2) if peak > 0 else 0.0
        return {
            "cash_minor": cash,
            "positions_value_minor": positions_value,
            "equity_minor": equity,
            "peak_equity_minor": peak,
            "drawdown_pct": drawdown_pct,
            "circuit_breaker": _state(self.conn, "circuit_breaker", "false") == "true",
            "circuit_breaker_reason": _state(self.conn, "circuit_breaker_reason", ""),
            "realised_pnl_today_minor": realised_today,
            "open_orders": open_orders,
            "positions": pos,
            "limits": limits,
            "emergency_stop": _state(self.conn, "emergency_stop", "false") == "true",
            "live_enabled": _state(self.conn, "live_enabled", "false") == "true",
            "mode": _state(self.conn, "mode", "paper"),
            "simulated_valuation": True,
            "generated_at": iso_now(),
        }

    def reset_circuit_breaker(self, session: dict, reason: str = "") -> dict:
        from .store_audit import ApiError, audit
        if not session or session.get("role") != "admin":
            raise ApiError(403, "admin_required", "only an administrator may reset the circuit breaker")
        _set_state(self.conn, "circuit_breaker", "false")
        _set_state(self.conn, "circuit_breaker_reason", "")
        audit(self.conn, session["email"], "risk.circuit_breaker_reset", {"reason": str(reason or "")[:240]})
        return self.risk_status()

    # --------------------------------------------------------------- evaluate
    def evaluate_order(self, order: dict, price_minor: int, actor: str = "") -> Tuple[bool, List[str], Dict[str, int]]:
        reasons: List[str] = []
        symbol = order["symbol"]
        side = order["side"]
        qty = float(order["qty"])
        notional = int(round(qty * price_minor))
        metrics: Dict[str, int] = {"price_minor": price_minor, "notional_minor": notional}

        if _state(self.conn, "emergency_stop", "false") == "true":
            reasons.append("emergency_stop_active")
        max_notional = _limit(self.conn, "global", "max_order_notional_minor")
        metrics["max_order_notional_minor"] = max_notional
        if max_notional and notional > max_notional:
            reasons.append(f"max_order_notional_exceeded:{notional}>{max_notional}")

        pos_row = self.conn.execute("SELECT qty, avg_cost_minor FROM positions WHERE symbol = ?", (symbol,)).fetchone()
        current_qty = pos_row["qty"] if pos_row else 0.0
        max_pos = _limit(self.conn, "symbol", symbol)
        metrics["max_position_notional_minor"] = max_pos
        if side == "sell":
            if current_qty <= 0 or qty > current_qty + 1e-9:
                reasons.append(f"insufficient_position:{current_qty}")
            projected_notional = int(round((current_qty - qty) * price_minor))
        else:
            projected_notional = int(round((current_qty + qty) * price_minor))
        if max_pos and projected_notional > max_pos:
            reasons.append(f"max_position_notional_exceeded:{projected_notional}>{max_pos}")

        max_open = _limit(self.conn, "global", "max_open_orders")
        open_count = self.conn.execute("SELECT COUNT(*) AS c FROM orders WHERE status IN ('accepted','proposed')").fetchone()["c"]
        metrics["open_orders"] = open_count
        metrics["max_open_orders"] = max_open
        if max_open and open_count >= max_open:
            reasons.append(f"max_open_orders_exceeded:{open_count}>={max_open}")

        status = self.risk_status()
        # --- drawdown circuit breaker
        max_dd = _limit(self.conn, "global", "max_drawdown_pct")
        metrics["drawdown_pct_x100"] = int(status["drawdown_pct"] * 100)
        metrics["max_drawdown_pct"] = max_dd
        breaker = bool(status.get("circuit_breaker"))
        if not breaker and max_dd and status["drawdown_pct"] > max_dd:
            breaker = True
            reason_txt = f"drawdown {status['drawdown_pct']}% exceeded max {max_dd}%"
            _set_state(self.conn, "circuit_breaker", "true")
            _set_state(self.conn, "circuit_breaker_reason", reason_txt)
            from .alerts import add_alert
            from .store_audit import audit
            audit(self.conn, actor or "risk-engine", "risk.circuit_breaker_tripped",
                  {"drawdown_pct": status["drawdown_pct"], "max_drawdown_pct": max_dd, "equity_minor": status["equity_minor"]})
            add_alert(self.conn, "critical", "circuit_breaker", "circuit breaker tripped: " + reason_txt)
        if breaker and side == "buy":
            reasons.append("circuit_breaker_active")
        # --- asset-class concentration (risk-increasing buys only)
        if side == "buy":
            max_pct = _limit(self.conn, "global", "max_asset_class_pct")
            inst = self.conn.execute("SELECT asset_class FROM instruments WHERE symbol = ?", (symbol,)).fetchone()
            aclass = inst["asset_class"] if inst else "unknown"
            class_value = 0
            for p in status["positions"]:
                pi = self.conn.execute("SELECT asset_class FROM instruments WHERE symbol = ?", (p["symbol"],)).fetchone()
                if pi and pi["asset_class"] == aclass:
                    try:
                        from .marketdata import SimulatedMarketData
                        pp = SimulatedMarketData(self.conn).get_ticker(p["symbol"])["price_minor"]
                    except Exception:  # noqa: BLE001
                        pp = p["avg_cost_minor"]
                    class_value += int(round(p["qty"] * pp))
            equity = int(status["equity_minor"])
            after_class = class_value + notional
            pct = (100.0 * after_class / equity) if equity > 0 else 0.0
            metrics["asset_class_after_pct_x100"] = int(round(pct * 100))
            metrics["max_asset_class_pct"] = max_pct
            if max_pct and pct > max_pct:
                reasons.append(f"max_asset_class_concentration_exceeded:{aclass}:{round(pct, 2)}>{max_pct}")
        daily_loss = int(status["realised_pnl_today_minor"])
        max_daily_loss = _limit(self.conn, "global", "max_daily_loss_minor")
        metrics["realised_pnl_today_minor"] = daily_loss
        metrics["max_daily_loss_minor"] = max_daily_loss
        if max_daily_loss and daily_loss < -max_daily_loss:
            reasons.append(f"max_daily_loss_exceeded:{-daily_loss}>{max_daily_loss}")

        min_reserve = _limit(self.conn, "global", "min_reserve_minor")
        if side == "buy":
            cash = int(status["cash_minor"])
            after = cash - notional
            metrics["cash_after_minor"] = after
            metrics["min_reserve_minor"] = min_reserve
            if notional > cash:
                reasons.append(f"insufficient_cash:{notional}>{cash}")
            elif min_reserve and after < min_reserve:
                reasons.append(f"min_reserve_breached:{after}<{min_reserve}")

        return (len(reasons) == 0), reasons, metrics

    def set_limit(self, scope: str, key: str, value_minor: int, actor: str) -> dict:
        scope, key = str(scope).strip(), str(key).strip()
        if scope not in ("global", "symbol"):
            from .store_audit import ApiError
            raise ApiError(422, "invalid_scope", "limit scope must be global or symbol")
        if not key or len(key) > 40:
            from .store_audit import ApiError
            raise ApiError(422, "invalid_key", "limit key is required")
        if isinstance(value_minor, bool) or not isinstance(value_minor, int) or value_minor < 0:
            from .store_audit import ApiError
            raise ApiError(422, "invalid_value", "limit value must be a non-negative integer in minor units")
        from .store_audit import audit
        from .db import connect  # noqa: F401
        row = self.conn.execute("SELECT * FROM risk_limits WHERE scope = ? AND key = ?", (scope, key)).fetchone()
        previous = row["value_minor"] if row else None
        if row:
            self.conn.execute(
                "UPDATE risk_limits SET value_minor = ?, updated_at = ?, updated_by = ? WHERE scope = ? AND key = ?",
                (value_minor, iso_now(), actor, scope, key),
            )
        else:
            self.conn.execute(
                "INSERT INTO risk_limits(scope, key, value_minor, description, updated_at, updated_by) VALUES (?,?,?,?,?,?)",
                (scope, key, value_minor, "", iso_now(), actor),
            )
        audit(self.conn, actor, "risk.limit_changed",
              {"scope": scope, "key": key, "previous": previous, "new": value_minor})
        return {"scope": scope, "key": key, "previous": previous, "value_minor": value_minor}
