"""Trading service: risk-gated paper orders with deterministic simulated fills,
ledger settlement and portfolio position updates. Live orders are gated and
honestly refused while no exchange adapter is connected."""

from __future__ import annotations

import math
import threading

from .alerts import add_alert
from .ledger import LedgerService
from .adapters import NullExchangeAdapter
from .marketdata import SimulatedMarketData
from .policy import PolicyEngine
from .risk import RiskEngine
from .store_audit import ApiError, audit, iso_now

FEE_BPS = 10
SLIPPAGE_BPS = 3

_LOCK = threading.RLock()


class TradingService:
    def __init__(self, conn, live_adapter=None):
        self.conn = conn
        self.market = SimulatedMarketData(conn)
        self.risk = RiskEngine(conn)
        self.policy = PolicyEngine(conn)
        self.ledger = LedgerService(conn)
        # No live provider is connected by default; injection is for contract tests only.
        if live_adapter is not None:
            self.live_adapter = live_adapter
        else:
            try:
                row = self.conn.execute("SELECT value FROM system_state WHERE key = 'live_adapter'").fetchone()
                choice = row["value"] if row else "null"
            except Exception:  # noqa: BLE001
                choice = "null"
            if choice == "binance_spot":
                from .providers import BinanceSpotAdapter
                self.live_adapter = BinanceSpotAdapter(self.conn)
            else:
                self.live_adapter = NullExchangeAdapter()

    # ------------------------------------------------------------------ orders
    def place_order(self, session: dict, payload: dict) -> dict:
        if not isinstance(payload, dict):
            raise ApiError(422, "invalid_order", "order payload must be an object")
        client_order_id = str(payload.get("client_order_id") or "").strip()
        if not client_order_id or len(client_order_id) > 80:
            raise ApiError(422, "invalid_client_order_id", "client_order_id is required (idempotency key, max 80 characters)")
        existing = self.conn.execute("SELECT * FROM orders WHERE client_order_id = ?", (client_order_id,)).fetchone()
        if existing:
            return self.get_order(existing["id"])

        symbol = str(payload.get("symbol") or "").strip().upper()
        side = str(payload.get("side") or "").strip().lower()
        order_type = str(payload.get("order_type") or "market").strip().lower()
        mode = str(payload.get("mode") or "paper").strip().lower()
        proposed_by = str(payload.get("proposed_by") or "human").strip().lower()
        approval_ref = str(payload.get("approval_ref") or "").strip()[:120]
        qty_raw = payload.get("qty")
        try:
            qty = float(qty_raw)
        except (TypeError, ValueError):
            raise ApiError(422, "invalid_qty", "qty must be a number")
        if not math.isfinite(qty) or qty <= 0 or qty > 1e9:
            raise ApiError(422, "invalid_qty", "qty must be a positive finite number")
        if side not in ("buy", "sell"):
            raise ApiError(422, "invalid_side", "side must be buy or sell")
        if order_type not in ("market", "limit", "stop", "stop_limit", "trailing_stop"):
            raise ApiError(422, "invalid_order_type", "order_type must be market, limit, stop, stop_limit or trailing_stop")
        if mode not in ("research", "paper", "live"):
            raise ApiError(422, "invalid_mode", "mode must be research, paper or live")
        if proposed_by not in ("human", "ai"):
            raise ApiError(422, "invalid_proposed_by", "proposed_by must be human or ai")
        limit_price = payload.get("limit_price_minor")
        if order_type in ("limit", "stop_limit"):
            if isinstance(limit_price, bool) or not isinstance(limit_price, int) or limit_price <= 0:
                raise ApiError(422, "invalid_limit_price", "limit_price_minor must be a positive integer for limit and stop_limit orders")
        else:
            limit_price = None
        stop_price = payload.get("stop_price_minor")
        if order_type in ("stop", "stop_limit"):
            if isinstance(stop_price, bool) or not isinstance(stop_price, int) or stop_price <= 0:
                raise ApiError(422, "invalid_stop_price", "stop_price_minor must be a positive integer for stop and stop_limit orders")
        else:
            stop_price = None
        trailing_pct = payload.get("trailing_pct")
        if order_type == "trailing_stop":
            if isinstance(trailing_pct, bool) or not isinstance(trailing_pct, (int, float)) or not (0 < float(trailing_pct) <= 50):
                raise ApiError(422, "invalid_trailing_pct", "trailing_pct must be a number in (0, 50] for trailing_stop orders")
            trailing_pct = float(trailing_pct)
        else:
            trailing_pct = None
        tif = str(payload.get("time_in_force") or "gtc").strip().lower()
        if tif not in ("gtc", "day", "ioc", "fok"):
            raise ApiError(422, "invalid_time_in_force", "time_in_force must be gtc, day, ioc or fok")
        if tif in ("ioc", "fok") and order_type in ("stop", "stop_limit", "trailing_stop"):
            raise ApiError(422, "invalid_time_in_force", "ioc/fok are only valid for limit orders")
        expires_at = None
        if tif == "day":
            expires_at = iso_now()[:10] + "T23:59:59Z"

        inst = self.conn.execute("SELECT * FROM instruments WHERE symbol = ?", (symbol,)).fetchone()
        if not inst:
            raise ApiError(404, "instrument_not_found", f"instrument '{symbol}' is not registered")
        if not inst["enabled"]:
            raise ApiError(422, "instrument_disabled", f"instrument '{symbol}' is disabled")

        ticker = self.market.get_ticker(symbol)
        price = ticker["price_minor"]
        now = iso_now()
        with _LOCK:
            cur = self.conn.execute(
                "INSERT INTO orders(client_order_id, user_id, symbol, side, qty, order_type, limit_price_minor, stop_price_minor, "
                "time_in_force, expires_at, mode, proposed_by, approval_ref, status, reason, created_at, trailing_pct, trail_extreme_minor) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,'proposed','',?,?,?)",
                (client_order_id, session["id"], symbol, side, qty, order_type, limit_price, stop_price,
                 tif, expires_at, mode, proposed_by, approval_ref, now, trailing_pct, None),
            )
            order_id = int(cur.lastrowid)

            risk_price = stop_price if (order_type in ("stop", "stop_limit") and stop_price) else price
            risk_ok, risk_reasons, metrics = self.risk.evaluate_order(
                {"symbol": symbol, "side": side, "qty": qty}, risk_price, actor=session.get("email", ""))
            audit(self.conn, session["email"], "risk.evaluation",
                  {"order_id": order_id, "approved": risk_ok, "reasons": risk_reasons, "metrics": metrics})
            if not risk_ok:
                self.conn.execute("UPDATE orders SET status='risk_rejected', reason=? WHERE id=?",
                                  ("risk:" + ";".join(risk_reasons), order_id))
                audit(self.conn, session["email"], "order.risk_rejected", {"order_id": order_id, "reasons": risk_reasons})
                add_alert(self.conn, "warning", "risk_rejection", f"order {order_id} rejected by risk: " + ";".join(risk_reasons))
                return self.get_order(order_id)

            policy_ok, policy_reason, _ = self.policy.evaluate_order(
                {"mode": mode, "proposed_by": proposed_by, "approval_ref": approval_ref}, session)
            audit(self.conn, session["email"], "policy.evaluation",
                  {"order_id": order_id, "approved": policy_ok, "reason": policy_reason})
            if not policy_ok:
                self.conn.execute("UPDATE orders SET status='policy_rejected', reason=? WHERE id=?",
                                  ("policy:" + policy_reason, order_id))
                audit(self.conn, session["email"], "order.policy_rejected", {"order_id": order_id, "reason": policy_reason})
                add_alert(self.conn, "warning", "policy_rejection", f"order {order_id} rejected by policy: {policy_reason}")
                return self.get_order(order_id)

            if mode == "live":
                try:
                    resp = self.live_adapter.place_order({"id": order_id, "symbol": symbol, "side": side, "qty": qty})
                except ApiError as exc:
                    self.conn.execute("UPDATE orders SET status='rejected', reason=? WHERE id=?",
                                      (f"live:{exc.code}:{exc.message}"[:240], order_id))
                    audit(self.conn, session["email"], "order.live_rejected", {"order_id": order_id, "reason": exc.code})
                    return self.get_order(order_id)
                # Only a simulated sandbox adapter can accept here; it never places a real trade.
                adapter_name = getattr(self.live_adapter, "name", "unknown")
                simul = bool(getattr(self.live_adapter, "simulated", False))
                reason = (f"accepted by {adapter_name} (SIMULATED sandbox, not a live venue; adapter_id="
                          f"{resp.get('id', '?')})" if simul else f"accepted by {adapter_name}")
                self.conn.execute("UPDATE orders SET status='accepted', reason=? WHERE id=?", (reason[:240], order_id))
                audit(self.conn, session["email"], "order.live_routed",
                      {"order_id": order_id, "adapter": adapter_name, "simulated": simul})
                return self.get_order(order_id)

            # paper mode: accept
            self.conn.execute("UPDATE orders SET status='accepted', reason='' WHERE id=?", (order_id,))
            audit(self.conn, session["email"], "order.accepted", {"order_id": order_id, "mode": mode, "order_type": order_type, "tif": tif})

            fill_price = None
            if order_type == "market":
                fill_price = price + (int(round(price * SLIPPAGE_BPS / 10000)) if side == "buy" else -int(round(price * SLIPPAGE_BPS / 10000)))
            elif order_type == "limit":
                marketable = (side == "buy" and limit_price >= price) or (side == "sell" and limit_price <= price)
                if marketable:
                    fill_price = limit_price
                elif tif in ("ioc", "fok"):
                    self.conn.execute("UPDATE orders SET status='cancelled', reason=? WHERE id=?",
                                      (f"{tif}_not_filled: limit {limit_price} not marketable at {price}", order_id))
                    audit(self.conn, session["email"], "order.cancelled", {"order_id": order_id, "reason": tif})
                    return self.get_order(order_id)
                else:
                    self.conn.execute("UPDATE orders SET reason=? WHERE id=?",
                                      (f"resting limit {limit_price} (tif {tif})", order_id))
            elif order_type == "trailing_stop":
                self.conn.execute("UPDATE orders SET trail_extreme_minor=?, reason=? WHERE id=?",
                                  (price, f"awaiting trailing trigger ({trailing_pct}%)", order_id))
                return self.get_order(order_id)
            else:  # stop / stop_limit: rests until the trigger price is reached
                label = "stop" if order_type == "stop" else f"stop_limit {stop_price}/{limit_price}"
                self.conn.execute("UPDATE orders SET reason=? WHERE id=?", (f"awaiting trigger: {label}"[:240], order_id))
                return self.get_order(order_id)
            if fill_price is not None:
                self._fill(order_id, fill_price)
            return self.get_order(order_id)

    def _fill(self, order_id: int, fill_price: int) -> None:
        order = dict(self.conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone())
        symbol, side, qty = order["symbol"], order["side"], float(order["qty"])
        notional = int(round(qty * fill_price))
        fee = max(1, int(round(notional * FEE_BPS / 10000)))
        actor = self.conn.execute("SELECT email FROM users WHERE id = ?", (order["user_id"],)).fetchone()["email"]
        pos = self.conn.execute("SELECT * FROM positions WHERE symbol = ?", (symbol,)).fetchone()

        if side == "buy":
            self.ledger.post_entry(
                f"order-{order_id}-fill",
                f"Paper trade fill: buy {qty} {symbol} @ {fill_price}",
                [
                    {"account_code": "1100", "direction": "debit", "amount_minor": notional},
                    {"account_code": "5000", "direction": "debit", "amount_minor": fee},
                    {"account_code": "1000", "direction": "credit", "amount_minor": notional + fee},
                ],
                actor,
            )
            old_qty = pos["qty"] if pos else 0.0
            old_cost = pos["avg_cost_minor"] if pos else 0.0
            new_qty = old_qty + qty
            new_avg = (old_qty * old_cost + notional) / new_qty if new_qty else 0.0
            if pos:
                self.conn.execute("UPDATE positions SET qty=?, avg_cost_minor=?, updated_at=? WHERE symbol=?",
                                  (new_qty, new_avg, iso_now(), symbol))
            else:
                self.conn.execute("INSERT INTO positions(symbol, qty, avg_cost_minor, updated_at) VALUES (?,?,?,?)",
                                  (symbol, new_qty, new_avg, iso_now()))
        else:
            if not pos or qty > pos["qty"] + 1e-9:
                raise ApiError(409, "insufficient_position", "sell quantity exceeds held position")
            gross = notional
            net = gross - fee
            cost_basis = int(round(qty * pos["avg_cost_minor"]))
            # disposal P&L excludes fees (fees are expensed separately to 5000)
            pnl = gross - cost_basis
            lines = [
                {"account_code": "1000", "direction": "debit", "amount_minor": net},
                {"account_code": "5000", "direction": "debit", "amount_minor": fee},
                {"account_code": "1100", "direction": "credit", "amount_minor": cost_basis},
            ]
            if pnl >= 0:
                lines.append({"account_code": "4000", "direction": "credit", "amount_minor": pnl})
            else:
                lines.append({"account_code": "5100", "direction": "debit", "amount_minor": -pnl})
            self.ledger.post_entry(f"order-{order_id}-fill",
                                   f"Paper trade fill: sell {qty} {symbol} @ {fill_price}", lines, actor)
            remaining = pos["qty"] - qty
            if remaining <= 1e-9:
                self.conn.execute("DELETE FROM positions WHERE symbol = ?", (symbol,))
            else:
                self.conn.execute("UPDATE positions SET qty=?, updated_at=? WHERE symbol=?",
                                  (remaining, iso_now(), symbol))

        self.conn.execute(
            "UPDATE orders SET status='filled', filled_price_minor=?, filled_qty=?, fee_minor=?, filled_at=?, reason='' WHERE id=?",
            (fill_price, qty, fee, iso_now(), order_id),
        )
        audit(self.conn, actor, "order.filled",
              {"order_id": order_id, "symbol": symbol, "side": side, "qty": qty,
               "fill_price_minor": fill_price, "fee_minor": fee, "simulated": True})
        try:
            from .ws import BUS
            BUS.publish("order.filled", {"order_id": order_id, "symbol": symbol, "side": side, "qty": qty,
                                         "fill_price_minor": fill_price, "fee_minor": fee})
        except Exception:  # noqa: BLE001
            pass
        # keep the equity curve current for the dashboard / performance report
        try:
            from .portfolio import PortfolioService
            PortfolioService(self.conn).take_snapshot("fill", actor)
        except Exception:  # noqa: BLE001 - snapshot failure must never break a fill
            pass

    def cancel_order(self, session: dict, order_id: int) -> dict:
        with _LOCK:
            order = self.get_order(order_id)
            if order["status"] != "accepted":
                raise ApiError(409, "not_cancellable", f"order is {order['status']} and cannot be cancelled")
            self.conn.execute("UPDATE orders SET status='cancelled', reason='cancelled by user' WHERE id=?", (order_id,))
            audit(self.conn, session["email"], "order.cancelled", {"order_id": order_id})
            return self.get_order(order_id)

    def get_order(self, order_id: int) -> dict:
        row = self.conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if not row:
            raise ApiError(404, "order_not_found", f"order {order_id} does not exist")
        return dict(row)

    def list_orders(self, limit: int = 100) -> list:
        return [dict(r) for r in self.conn.execute("SELECT * FROM orders ORDER BY id DESC LIMIT ?", (limit,))]


    # ------------------------------------------------------------ protections
    def set_protection(self, session: dict, symbol: str, stop_loss_minor=None, take_profit_minor=None) -> dict:
        if not session or session.get("role") not in ("trader", "admin"):
            raise ApiError(403, "forbidden", "traders or administrators may set position protections")
        symbol = str(symbol or "").strip().upper()
        pos = self.conn.execute("SELECT * FROM positions WHERE symbol = ?", (symbol,)).fetchone()
        if not pos:
            raise ApiError(404, "position_not_found", f"no open position in '{symbol}'")
        for name, val in (("stop_loss_minor", stop_loss_minor), ("take_profit_minor", take_profit_minor)):
            if val is not None and (isinstance(val, bool) or not isinstance(val, int) or val <= 0):
                raise ApiError(422, "invalid_" + name, f"{name} must be a positive integer in minor units or null")
        if stop_loss_minor is None and take_profit_minor is None:
            raise ApiError(422, "invalid_protection", "provide stop_loss_minor and/or take_profit_minor")
        self.conn.execute("UPDATE positions SET stop_loss_minor = ?, take_profit_minor = ?, updated_at = ? WHERE symbol = ?",
                          (stop_loss_minor, take_profit_minor, iso_now(), symbol))
        audit(self.conn, session["email"], "position.protection_set",
              {"symbol": symbol, "stop_loss_minor": stop_loss_minor, "take_profit_minor": take_profit_minor})
        row = self.conn.execute("SELECT * FROM positions WHERE symbol = ?", (symbol,)).fetchone()
        return dict(row)

    def evaluate_protections(self, session: dict) -> dict:
        """Check stop-loss / take-profit levels against simulated prices and place
        deterministic PAPER market sells when a level is breached."""
        if not session or session.get("role") not in ("trader", "admin"):
            raise ApiError(403, "forbidden", "traders or administrators may evaluate protections")
        triggered = []
        today = iso_now()[:10]
        rows = [dict(r) for r in self.conn.execute(
            "SELECT * FROM positions WHERE stop_loss_minor IS NOT NULL OR take_profit_minor IS NOT NULL ORDER BY symbol")]
        for pos in rows:
            symbol = pos["symbol"]
            try:
                price = self.market.get_ticker(symbol)["price_minor"]
            except ApiError:
                continue
            kind = None
            if pos["stop_loss_minor"] is not None and price <= pos["stop_loss_minor"]:
                kind = "stop_loss"
            elif pos["take_profit_minor"] is not None and price >= pos["take_profit_minor"]:
                kind = "take_profit"
            if not kind:
                continue
            order = self.place_order(session, {
                "client_order_id": f"protect-{kind}-{symbol}-{today}",
                "symbol": symbol, "side": "sell", "qty": float(pos["qty"]),
                "order_type": "market", "mode": "paper", "proposed_by": "human",
            })
            triggered.append({"symbol": symbol, "trigger": kind, "price_minor": price, "order": order})
            audit(self.conn, session["email"], "position.protection_triggered",
                  {"symbol": symbol, "trigger": kind, "price_minor": price, "order_id": order["id"]})
        return {"evaluated": len(rows), "triggered": triggered, "price_source": "simulated"}


    # -------------------------------------------------------- trigger orders
    def evaluate_triggers(self, session: dict) -> dict:
        """Evaluate resting stop / stop_limit orders and expired day orders
        against the simulated price. Resting limit orders that became marketable
        on a triggered stop_limit are filled at their limit price."""
        if not session or session.get("role") not in ("trader", "admin"):
            raise ApiError(403, "forbidden", "traders or administrators may evaluate trigger orders")
        now = iso_now()
        results = []
        triggered = 0
        expired = 0
        rows = [dict(r) for r in self.conn.execute("SELECT * FROM orders WHERE status='accepted' ORDER BY id")]
        for o in rows:
            # expiry of DAY orders
            if o.get("expires_at") and now > o["expires_at"]:
                self.conn.execute("UPDATE orders SET status='cancelled', reason='expired' WHERE id=?", (o["id"],))
                audit(self.conn, session["email"], "order.expired", {"order_id": o["id"]})
                results.append({"order_id": o["id"], "symbol": o["symbol"], "action": "expired"})
                expired += 1
                continue
            if o["order_type"] == "trailing_stop":
                try:
                    price = self.market.get_ticker(o["symbol"])["price_minor"]
                except ApiError:
                    continue
                already = bool(o.get("triggered_at"))
                pct = float(o.get("trailing_pct") or 0) / 100.0
                extreme = o.get("trail_extreme_minor")
                if o["side"] == "sell":
                    extreme = max(int(extreme or price), price)
                    hit = price <= extreme * (1.0 - pct)
                else:
                    extreme = min(int(extreme or price), price)
                    hit = price >= extreme * (1.0 + pct)
                self.conn.execute("UPDATE orders SET trail_extreme_minor=?, reason=? WHERE id=?",
                                  (extreme, f"trailing {o['trailing_pct']}% extreme {extreme} last {price}"[:240], o["id"]))
                if not hit or already:
                    continue
                self.conn.execute("UPDATE orders SET triggered_at=? WHERE id=?", (now, o["id"]))
                triggered += 1
                audit(self.conn, session["email"], "order.triggered",
                      {"order_id": o["id"], "symbol": o["symbol"], "order_type": "trailing_stop",
                       "extreme_minor": extreme, "price_minor": price, "simulated": True})
                fill_price = price + (int(round(price * SLIPPAGE_BPS / 10000)) if o["side"] == "buy" else -int(round(price * SLIPPAGE_BPS / 10000)))
                try:
                    self._fill(o["id"], fill_price); action = "filled"
                except ApiError as exc:
                    self.conn.execute("UPDATE orders SET status='rejected', reason=? WHERE id=?", (f"trigger_failed:{exc.code}"[:240], o["id"]))
                    action = "rejected"
                results.append({"order_id": o["id"], "symbol": o["symbol"], "action": action, "price_minor": price})
                continue
            if o["order_type"] not in ("stop", "stop_limit"):
                continue
            try:
                price = self.market.get_ticker(o["symbol"])["price_minor"]
            except ApiError:
                continue
            already = bool(o.get("triggered_at"))
            if not already:
                stop = o["stop_price_minor"]
                hit = (o["side"] == "buy" and price >= stop) or (o["side"] == "sell" and price <= stop)
                if not hit:
                    continue
                self.conn.execute("UPDATE orders SET triggered_at=? WHERE id=?", (now, o["id"]))
                triggered += 1
                audit(self.conn, session["email"], "order.triggered",
                      {"order_id": o["id"], "symbol": o["symbol"], "order_type": o["order_type"],
                       "stop_price_minor": stop, "price_minor": price, "simulated": True})
            fill_price = None
            if o["order_type"] == "stop":
                if already:
                    continue
                fill_price = price + (int(round(price * SLIPPAGE_BPS / 10000)) if o["side"] == "buy" else -int(round(price * SLIPPAGE_BPS / 10000)))
            else:
                lim = o["limit_price_minor"]
                marketable = (o["side"] == "buy" and lim >= price) or (o["side"] == "sell" and lim <= price)
                if marketable:
                    fill_price = lim
            if fill_price is not None:
                try:
                    self._fill(o["id"], fill_price)
                    action = "filled"
                except ApiError as exc:
                    self.conn.execute("UPDATE orders SET status='rejected', reason=? WHERE id=?",
                                      (f"trigger_failed:{exc.code}"[:240], o["id"]))
                    action = "rejected"
            else:
                self.conn.execute("UPDATE orders SET reason=? WHERE id=?",
                                  (f"triggered at {price}; limit {o['limit_price_minor']} resting"[:240], o["id"]))
                action = "triggered_limit_resting"
            results.append({"order_id": o["id"], "symbol": o["symbol"], "action": action, "price_minor": price})
        return {"evaluated": len(rows), "triggered": triggered, "expired": expired,
                "results": results, "price_source": "simulated"}


    # ---------------------------------------------------- cancel / replace (modify)
    def modify_order(self, session: dict, order_id: int, changes: dict) -> dict:
        if not session or session.get("role") not in ("trader", "admin"):
            raise ApiError(403, "forbidden", "traders or administrators may modify open orders")
        with _LOCK:
            o = self.get_order(order_id)
            if o["status"] != "accepted":
                raise ApiError(409, "not_modifiable", f"order is {o['status']} and cannot be modified")
            if o.get("triggered_at") and o["order_type"] in ("stop", "stop_limit"):
                raise ApiError(409, "already_triggered", "a triggered order cannot be modified")
            updates, audit_changes = {}, {}
            if "qty" in changes and changes["qty"] is not None:
                try:
                    q = float(changes["qty"])
                except (TypeError, ValueError):
                    raise ApiError(422, "invalid_qty", "qty must be a number")
                if not math.isfinite(q) or q <= 0:
                    raise ApiError(422, "invalid_qty", "qty must be positive")
                updates["qty"] = q; audit_changes["qty"] = q
            for key in ("limit_price_minor", "stop_price_minor"):
                if key in changes and changes[key] is not None:
                    v = changes[key]
                    if isinstance(v, bool) or not isinstance(v, int) or v <= 0:
                        raise ApiError(422, "invalid_" + key, f"{key} must be a positive integer")
                    updates[key] = v; audit_changes[key] = v
            if "time_in_force" in changes and changes["time_in_force"]:
                tif = str(changes["time_in_force"]).lower()
                if tif not in ("gtc", "day"):
                    raise ApiError(422, "invalid_time_in_force", "modify supports gtc or day")
                updates["time_in_force"] = tif
                updates["expires_at"] = (iso_now()[:10] + "T23:59:59Z") if tif == "day" else None
                audit_changes["time_in_force"] = tif
            if not updates:
                raise ApiError(422, "no_changes", "provide qty, limit_price_minor, stop_price_minor and/or time_in_force")
            # domain checks against the (possibly new) order type
            otype = o["order_type"]
            if otype == "limit" and updates.get("limit_price_minor") is None:
                pass
            price = self.market.get_ticker(o["symbol"])["price_minor"]
            new_qty = updates.get("qty", o["qty"])
            risk_price = updates.get("stop_price_minor") or o.get("stop_price_minor") or price
            ok, reasons, _m = self.risk.evaluate_order({"symbol": o["symbol"], "side": o["side"], "qty": new_qty}, int(risk_price), actor=session["email"])
            if not ok:
                raise ApiError(422, "risk_rejected", "modified order fails risk: " + ";".join(reasons))
            sets = ", ".join(f"{k} = ?" for k in updates)
            self.conn.execute(f"UPDATE orders SET {sets}, reason='modified' WHERE id = ?", list(updates.values()) + [order_id])
            audit(self.conn, session["email"], "order.modified", {"order_id": order_id, "changes": audit_changes})
            return self.get_order(order_id)
