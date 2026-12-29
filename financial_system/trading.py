"""Trading service: risk-gated paper orders with deterministic simulated fills,
ledger settlement and portfolio position updates. Live orders are gated and
honestly refused while no exchange adapter is connected."""

from __future__ import annotations

import math
import threading

from .alerts import add_alert
from .ledger import LedgerService
from .marketdata import NullExchangeAdapter, SimulatedMarketData
from .policy import PolicyEngine
from .risk import RiskEngine
from .store_audit import ApiError, audit, iso_now

FEE_BPS = 10
SLIPPAGE_BPS = 3

_LOCK = threading.RLock()


class TradingService:
    def __init__(self, conn):
        self.conn = conn
        self.market = SimulatedMarketData(conn)
        self.risk = RiskEngine(conn)
        self.policy = PolicyEngine(conn)
        self.ledger = LedgerService(conn)
        self.live_adapter = NullExchangeAdapter()  # no live provider is connected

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
        if order_type not in ("market", "limit"):
            raise ApiError(422, "invalid_order_type", "order_type must be market or limit")
        if mode not in ("research", "paper", "live"):
            raise ApiError(422, "invalid_mode", "mode must be research, paper or live")
        if proposed_by not in ("human", "ai"):
            raise ApiError(422, "invalid_proposed_by", "proposed_by must be human or ai")
        limit_price = payload.get("limit_price_minor")
        if order_type == "limit":
            if isinstance(limit_price, bool) or not isinstance(limit_price, int) or limit_price <= 0:
                raise ApiError(422, "invalid_limit_price", "limit_price_minor must be a positive integer for limit orders")
        else:
            limit_price = None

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
                "INSERT INTO orders(client_order_id, user_id, symbol, side, qty, order_type, limit_price_minor, mode, "
                "proposed_by, approval_ref, status, reason, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,'proposed','',?)",
                (client_order_id, session["id"], symbol, side, qty, order_type, limit_price, mode,
                 proposed_by, approval_ref, now),
            )
            order_id = int(cur.lastrowid)

            risk_ok, risk_reasons, metrics = self.risk.evaluate_order(
                {"symbol": symbol, "side": side, "qty": qty}, price, actor=session.get("email", ""))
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
                    self.live_adapter.place_order({"id": order_id, "symbol": symbol, "side": side, "qty": qty})
                except ApiError as exc:
                    self.conn.execute("UPDATE orders SET status='rejected', reason=? WHERE id=?",
                                      (f"live:{exc.code}:{exc.message}"[:240], order_id))
                    audit(self.conn, session["email"], "order.live_rejected", {"order_id": order_id, "reason": exc.code})
                    return self.get_order(order_id)

            # paper mode: accept
            self.conn.execute("UPDATE orders SET status='accepted', reason='' WHERE id=?", (order_id,))
            audit(self.conn, session["email"], "order.accepted", {"order_id": order_id, "mode": mode})

            fill_price = None
            if order_type == "market":
                fill_price = price + (int(round(price * SLIPPAGE_BPS / 10000)) if side == "buy" else -int(round(price * SLIPPAGE_BPS / 10000)))
            else:
                marketable = (side == "buy" and limit_price >= price) or (side == "sell" and limit_price <= price)
                if marketable:
                    fill_price = limit_price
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
            pnl = net - cost_basis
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
