"""Trading service: risk-gated paper orders with deterministic simulated fills,
ledger settlement and portfolio position updates. Live orders are gated and
honestly refused while no exchange adapter is connected."""

from __future__ import annotations

import math
import sqlite3
import threading
from contextlib import nullcontext

from .alerts import add_alert
from .ledger import LedgerService
from .adapters import NullExchangeAdapter
from .marketdata import SimulatedMarketData
from .policy import PolicyEngine
from .risk import RiskEngine
from .store_audit import ApiError, audit, iso_now
from .db import atomic_write
from .paper_settlement import calculate_paper_settlement, PaperSettlement, FEE_BPS, SLIPPAGE_BPS  # noqa: F401

_LOCK = threading.RLock()


class TradingService:
    def __init__(self, conn, live_adapter=None):
        self.conn = conn
        self.market = SimulatedMarketData(conn)
        self.risk = RiskEngine(conn)
        self.policy = PolicyEngine(conn)
        self.ledger = LedgerService(conn)
        # No live provider is connected by default; injection is for contract tests only.
        self.live_adapter = live_adapter or NullExchangeAdapter()

    # ------------------------------------------------------------------ orders
    def place_order(self, session: dict, payload: dict) -> dict:
        if not isinstance(payload, dict):
            raise ApiError(422, "invalid_order", "order payload must be an object")
        client_order_id = payload.get("client_order_id")
        if not isinstance(client_order_id, str):
            raise ApiError(422, "invalid_client_order_id", "client_order_id must be text")
        client_order_id = client_order_id.strip()
        if not client_order_id or len(client_order_id) > 80:
            raise ApiError(422, "invalid_client_order_id", "client_order_id is required (idempotency key, max 80 characters)")
        symbol = str(payload.get("symbol") or "").strip().upper()
        side = str(payload.get("side") or "").strip().lower()
        order_type = str(payload.get("order_type") or "market").strip().lower()
        mode = str(payload.get("mode") or "paper").strip().lower()
        proposed_by = str(payload.get("proposed_by") or "human").strip().lower()
        approval_ref = payload.get("approval_ref")
        if approval_ref is None:
            approval_ref = ""
        if not isinstance(approval_ref, str) or len(approval_ref.strip()) > 120:
            raise ApiError(422, "invalid_approval_ref", "approval_ref must be text of at most 120 characters")
        approval_ref = approval_ref.strip()
        qty_raw = payload.get("qty")
        try:
            if isinstance(qty_raw, bool):
                raise ValueError("boolean quantity")
            qty = float(qty_raw)
        except (TypeError, ValueError, OverflowError):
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
            if isinstance(limit_price, bool) or not isinstance(limit_price, int) or not 0 < limit_price <= 2**63 - 1:
                raise ApiError(422, "invalid_limit_price", "limit_price_minor must be a positive integer for limit orders")
        else:
            limit_price = None

        intent = {"user_id": session["id"], "symbol": symbol, "side": side,
                  "qty": qty, "order_type": order_type, "limit_price_minor": limit_price,
                  "mode": mode, "proposed_by": proposed_by, "approval_ref": approval_ref}

        def replay():
            existing = self.conn.execute(
                "SELECT * FROM orders WHERE client_order_id = ?", (client_order_id,)).fetchone()
            if not existing:
                return None
            if not all(existing[field] == value for field, value in intent.items()):
                raise ApiError(409, "order_replay_conflict",
                               "client_order_id belongs to a different order intent")
            return dict(existing)

        # For PAPER only, serialize evaluation against settlement across DB
        # connections and roll back the order, position, ledger and audit as a
        # unit on unexpected failure. This transaction never spans live I/O.
        with _LOCK, (atomic_write(self.conn) if mode == "paper" else nullcontext()):
            prior = replay()
            if prior is not None:
                return prior
            inst = self.conn.execute("SELECT * FROM instruments WHERE symbol = ?", (symbol,)).fetchone()
            if not inst:
                raise ApiError(404, "instrument_not_found", f"instrument '{symbol}' is not registered")
            if not inst["enabled"]:
                raise ApiError(422, "instrument_disabled", f"instrument '{symbol}' is disabled")
            ticker = self.market.get_ticker(symbol)
            price = ticker["price_minor"]
            paper_settlement = (calculate_paper_settlement(side, qty, price, order_type, limit_price)
                                if mode == "paper" else None)
            now = iso_now()
            try:
                cur = self.conn.execute(
                    "INSERT INTO orders(client_order_id, user_id, symbol, side, qty, order_type, limit_price_minor, mode, "
                    "proposed_by, approval_ref, status, reason, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,'proposed','',?)",
                    (client_order_id, session["id"], symbol, side, qty, order_type, limit_price, mode,
                     proposed_by, approval_ref, now),
                )
            except sqlite3.IntegrityError:
                # A second process may have won the unique ID insert. Only
                # return an exact same-actor receipt; never repeat settlement.
                prior = replay()
                if prior is not None:
                    return prior
                raise
            order_id = int(cur.lastrowid)

            risk_ok, risk_reasons, metrics = self.risk.evaluate_order(
                {"symbol": symbol, "side": side, "qty": qty}, price, actor=session.get("email", ""),
                paper_settlement=paper_settlement,
                current_paper_order_id=order_id if mode == "paper" else None)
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
            audit(self.conn, session["email"], "order.accepted", {"order_id": order_id, "mode": mode})

            if paper_settlement is not None and paper_settlement.immediate_fill:
                self._fill(order_id, paper_settlement)
            return self.get_order(order_id)

    def _fill(self, order_id: int, settlement: PaperSettlement) -> None:
        order = dict(self.conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone())
        if (order["mode"] != "paper" or order["status"] != "accepted"
                or not settlement.immediate_fill or not self.conn.in_transaction):
            raise ApiError(409, "paper_settlement_required", "fill requires an accepted atomic paper order")
        symbol, side, qty = order["symbol"], order["side"], float(order["qty"])
        fill_price = settlement.price_minor
        notional = settlement.notional_minor
        fee = settlement.fee_minor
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
            if not pos or qty > pos["qty"]:
                raise ApiError(409, "insufficient_position", "sell quantity exceeds held position")
            gross = notional
            net = gross - fee
            cost_basis = int(round(qty * pos["avg_cost_minor"]))
            # disposal P&L excludes fees (fees are expensed separately to 5000)
            pnl = gross - cost_basis
            lines = [
                {"account_code": "1000", "direction": "debit", "amount_minor": net},
                {"account_code": "5000", "direction": "debit", "amount_minor": fee},
            ]
            # Ledger postings cannot have zero amounts. Zero gain/loss or a
            # sub-minor allocated basis does not require a zero posting.
            if cost_basis != 0:
                lines.append({"account_code": "1100", "direction": "credit", "amount_minor": cost_basis})
            if pnl > 0:
                lines.append({"account_code": "4000", "direction": "credit", "amount_minor": pnl})
            elif pnl < 0:
                lines.append({"account_code": "5100", "direction": "debit", "amount_minor": -pnl})
            self.ledger.post_entry(f"order-{order_id}-fill",
                                   f"Paper trade fill: sell {qty} {symbol} @ {fill_price}", lines, actor)
            remaining = pos["qty"] - qty
            if remaining <= 0:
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
