"""Simple deterministic risk forecasting and P&L attribution."""

from __future__ import annotations

import math
from typing import Dict, List

from ..marketdata import SimulatedMarketData
from ..store_audit import ApiError
from .features import daily_returns, stdev


def forecast(conn, symbol: str, days: int = 120) -> Dict:
    symbol = str(symbol or "").strip().upper()
    cs = SimulatedMarketData(conn).get_candles(symbol, max(30, int(days)))
    closes = [float(c["price_minor"]) for c in cs]
    rets = sorted(daily_returns(closes))
    if len(rets) < 10:
        raise ApiError(422, "insufficient_history", "not enough history for a risk forecast")
    n = len(rets)

    def var_at(pct: float) -> float:
        idx = max(0, min(n - 1, int(math.floor((1.0 - pct) * n))))
        return max(0.0, -rets[idx] * 100.0)

    var95 = var_at(0.95)
    var99 = var_at(0.99)
    tail = [r for r in rets if -r * 100.0 >= var95]
    cvar95 = (sum(-r for r in tail) / len(tail)) * 100.0 if tail else var95
    return {
        "symbol": symbol,
        "lookback_days": len(rets),
        "var95_1d_pct": round(var95, 3),
        "var99_1d_pct": round(var99, 3),
        "cvar95_1d_pct": round(max(cvar95, var95), 3),
        "daily_vol_pct": round(stdev(rets) * 100.0, 3),
        "annualised_vol_pct": round(stdev(rets) * math.sqrt(365.0) * 100.0, 3),
        "method": "historical simulation on simulated prices (no parametric/EWMA assumptions)",
        "simulated": True,
        "note": "Historical VaR/CVaR from simulated price history; not a guarantee of maximum loss.",
    }


def realised_attribution(conn) -> Dict:
    """Realised P&L per symbol from a FIFO replay of filled paper orders, plus
    unrealised P&L from current positions (simulated valuation)."""
    positions: Dict[str, List[List[float]]] = {}  # symbol -> [[qty, price], ...] FIFO lots
    realised: Dict[str, float] = {}
    for o in conn.execute("SELECT * FROM orders WHERE status='filled' ORDER BY id"):
        sym, side, qty, price, fee = o["symbol"], o["side"], float(o["qty"]), float(o["filled_price_minor"]), float(o["fee_minor"] or 0)
        realised.setdefault(sym, 0.0)
        lots = positions.setdefault(sym, [])
        if side == "buy":
            lots.append([qty, price])
            realised[sym] -= fee
        else:
            remaining = qty
            cost = 0.0
            while remaining > 1e-12 and lots:
                lot = lots[0]
                take = min(remaining, lot[0])
                cost += take * lot[1]
                lot[0] -= take
                remaining -= take
                if lot[0] <= 1e-12:
                    lots.pop(0)
            proceeds = qty * price
            realised[sym] += proceeds - cost - fee
    market = SimulatedMarketData(conn)
    rows = []
    total_realised = 0.0
    total_unrealised = 0.0
    for sym in sorted(set(realised) | {r["symbol"] for r in conn.execute("SELECT symbol FROM positions")}):
        pos = conn.execute("SELECT qty, avg_cost_minor FROM positions WHERE symbol = ?", (sym,)).fetchone()
        qty = float(pos["qty"]) if pos else 0.0
        avg_cost = float(pos["avg_cost_minor"]) if pos else 0.0
        try:
            price = float(market.get_ticker(sym)["price_minor"]) if qty else 0.0
        except ApiError:
            price = avg_cost
        unreal = (price - avg_cost) * qty
        r = realised.get(sym, 0.0)
        total_realised += r
        total_unrealised += unreal
        rows.append({"symbol": sym, "realised_pnl_minor": round(r, 2), "open_qty": qty,
                     "unrealised_pnl_minor": round(unreal, 2), "total_pnl_minor": round(r + unreal, 2)})
    return {"by_symbol": rows, "total_realised_minor": round(total_realised, 2),
            "total_unrealised_minor": round(total_unrealised, 2),
            "total_pnl_minor": round(total_realised + total_unrealised, 2),
            "basis": "FIFO replay of filled paper orders; unrealised uses simulated prices; fees expensed on each fill"}
