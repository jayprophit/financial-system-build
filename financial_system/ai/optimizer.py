"""Inverse-volatility allocation optimiser over enabled instruments.

This is an ALLOCATION PROPOSAL only: it never places orders and never changes
risk limits. Weights are capped by the existing asset-class concentration limit.
"""

from __future__ import annotations

import math
from typing import Dict, List

from ..marketdata import SimulatedMarketData
from .features import daily_returns, stdev

ASSET_CLASSES = ("crypto", "etf", "bond")


def propose(conn, base_currency: str = "GBP") -> Dict:
    instruments = [dict(r) for r in conn.execute(
        "SELECT * FROM instruments WHERE enabled = 1 AND asset_class IN ('crypto','etf','bond') AND currency = ? ORDER BY symbol",
        (base_currency,))]
    market = SimulatedMarketData(conn)
    rows = []
    for inst in instruments:
        cs = market.get_candles(inst["symbol"], 120)
        rets = daily_returns([float(c["price_minor"]) for c in cs])
        vol = stdev(rets) * math.sqrt(365.0) if len(rets) > 1 else 0.0
        vol = max(vol, 1e-6)
        rows.append({"symbol": inst["symbol"], "name": inst["name"], "asset_class": inst["asset_class"],
                     "annualised_vol_pct": round(vol * 100.0, 2), "inv_vol": 1.0 / vol})
    if not rows:
        return {"weights": [], "note": "no enabled instruments in this currency", "simulated": True}
    cap = conn.execute("SELECT value_minor FROM risk_limits WHERE scope='global' AND key='max_asset_class_pct'").fetchone()
    cap_pct = float(cap["value_minor"]) if cap and cap["value_minor"] else 100.0
    # normalise inverse-vol weights, then cap per asset class (single pass redistribution)
    total_inv = sum(r["inv_vol"] for r in rows)
    for r in rows:
        r["weight"] = r["inv_vol"] / total_inv
    # per asset-class cap: if class total exceeds cap, scale class down and redistribute excess to uncapped
    for _ in range(3):
        class_totals: Dict[str, float] = {}
        for r in rows:
            class_totals[r["asset_class"]] = class_totals.get(r["asset_class"], 0.0) + r["weight"]
        excess = 0.0
        for r in rows:
            ct = class_totals[r["asset_class"]]
            if ct > cap_pct / 100.0 and ct > 0:
                new_w = r["weight"] * (cap_pct / 100.0) / ct
                excess += r["weight"] - new_w
                r["weight"] = new_w
        if excess <= 1e-9:
            break
        uncapped = [r for r in rows if class_totals[r["asset_class"]] <= cap_pct / 100.0]
        if not uncapped:
            break
        base = sum(r["weight"] for r in uncapped)
        for r in uncapped:
            r["weight"] += excess * (r["weight"] / base if base > 0 else 1.0 / len(uncapped))
    total = sum(r["weight"] for r in rows)
    weights = [{"symbol": r["symbol"], "name": r["name"], "asset_class": r["asset_class"],
                "weight_pct": round(100.0 * r["weight"] / total, 2),
                "annualised_vol_pct": r["annualised_vol_pct"]} for r in rows]
    # portfolio volatility estimate from weighted vols (no correlation matrix in this slice)
    port_vol = sum((w["weight_pct"] / 100.0) * (w["annualised_vol_pct"] / 100.0) for w in weights) * 100.0
    return {
        "method": "inverse-volatility weights, capped by max_asset_class_pct",
        "max_asset_class_pct": cap_pct,
        "weights": weights,
        "estimated_portfolio_vol_pct_upper_bound": round(port_vol, 2),
        "correlation_assumption": "none — weighted average of vols; no covariance matrix is estimated in this slice",
        "orders_placed": 0,
        "simulated": True,
        "note": "Allocation proposal only. Not advice; not an order; apply through /api/v1/orders with risk/policy gating.",
    }
