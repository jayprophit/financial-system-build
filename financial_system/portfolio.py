"""Portfolio valuation service (positions, cash, P&L, allocation)."""

from __future__ import annotations

from .store_audit import iso_now
from .marketdata import SimulatedMarketData


class PortfolioService:
    def __init__(self, conn):
        self.conn = conn
        self.market = SimulatedMarketData(conn)

    def snapshot(self, base_currency: str = "GBP") -> dict:
        cash_row = self.conn.execute(
            "SELECT COALESCE(SUM(CASE WHEN p.direction='debit' THEN p.amount_minor ELSE -p.amount_minor END),0) AS bal "
            "FROM postings p JOIN accounts a ON a.id = p.account_id WHERE a.code = '1000'"
        ).fetchone()
        cash = int(cash_row["bal"]) if cash_row else 0
        positions = []
        pos_value = 0
        pos_cost = 0
        for p in self.conn.execute("SELECT * FROM positions ORDER BY symbol"):
            inst = self.conn.execute("SELECT * FROM instruments WHERE symbol = ?", (p["symbol"],)).fetchone()
            try:
                price = self.market.get_ticker(p["symbol"])["price_minor"]
            except Exception:  # noqa: BLE001 - delisted/unknown instrument falls back to cost
                price = int(round(p["avg_cost_minor"]))
            value = int(round(p["qty"] * price))
            cost = int(round(p["qty"] * p["avg_cost_minor"]))
            pos_value += value
            pos_cost += cost
            positions.append({
                "symbol": p["symbol"], "name": inst["name"] if inst else p["symbol"],
                "asset_class": inst["asset_class"] if inst else "unknown",
                "qty": p["qty"], "avg_cost_minor": round(p["avg_cost_minor"], 2),
                "price_minor": price, "value_minor": value, "cost_basis_minor": cost,
                "unrealised_pnl_minor": value - cost,
                "stop_loss_minor": p["stop_loss_minor"], "take_profit_minor": p["take_profit_minor"],
                "simulated_price": True, "updated_at": p["updated_at"],
            })
        equity = cash + pos_value
        allocation = [{"symbol": "CASH", "asset_class": "cash", "value_minor": cash,
                       "pct": round(100.0 * cash / equity, 2) if equity else 0.0}]
        for pos in positions:
            allocation.append({"symbol": pos["symbol"], "asset_class": pos["asset_class"],
                               "value_minor": pos["value_minor"],
                               "pct": round(100.0 * pos["value_minor"] / equity, 2) if equity else 0.0})
        return {
            "base_currency": base_currency,
            "cash_minor": cash,
            "positions_value_minor": pos_value,
            "positions_cost_minor": pos_cost,
            "equity_minor": equity,
            "unrealised_pnl_minor": pos_value - pos_cost,
            "realised_pnl_minor": self._realised_pnl(),
            "positions": positions,
            "allocation": allocation,
            "valuation": "simulated",
        }

    def _realised_pnl(self) -> int:
        total = 0
        for row in self.conn.execute("SELECT direction, amount_minor FROM postings p JOIN accounts a ON a.id=p.account_id WHERE a.code IN ('4000','5100')"):
            # income (credit-normal) minus expense (debit-normal)
            acct_credit_minus_debit = row["amount_minor"] if row["direction"] == "credit" else -row["amount_minor"]
            total += acct_credit_minus_debit
        return total


    def take_snapshot(self, source: str = "manual", actor: str = "system") -> dict:
        snap = self.snapshot()
        ts = iso_now()
        cur = self.conn.execute(
            "INSERT INTO equity_snapshots(ts, equity_minor, cash_minor, positions_value_minor, source, created_by) VALUES (?,?,?,?,?,?)",
            (ts, int(snap["equity_minor"]), int(snap["cash_minor"]), int(snap["positions_value_minor"]), str(source)[:20], str(actor)[:120]))
        return {"id": int(cur.lastrowid), "ts": ts, "equity_minor": int(snap["equity_minor"]),
                "cash_minor": int(snap["cash_minor"]), "positions_value_minor": int(snap["positions_value_minor"]),
                "source": source}

    def list_snapshots(self, limit: int = 200) -> list:
        rows = self.conn.execute(
            "SELECT id, ts, equity_minor, cash_minor, positions_value_minor, source, created_by FROM equity_snapshots ORDER BY id ASC LIMIT ?",
            (max(1, min(int(limit), 1000)),))
        return [dict(r) for r in rows]
