"""Regime and anomaly classification from deterministic features."""

from __future__ import annotations

from typing import Dict


def classify(features: Dict) -> Dict:
    gap = float(features.get("sma_gap_pct", 0.0))
    vol = float(features.get("vol20_annualised_pct", 0.0))
    z = float(features.get("zscore_last_return", 0.0))
    rsi_v = float(features.get("rsi14", 50.0))
    mom30 = float(features.get("momentum_30d", 0.0))

    if gap > 0.5 and mom30 > 0:
        trend = "up"
    elif gap < -0.5 and mom30 < 0:
        trend = "down"
    else:
        trend = "sideways"

    if vol >= 60.0:
        volatility = "high"
    elif vol <= 25.0:
        volatility = "low"
    else:
        volatility = "normal"

    anomaly = abs(z) >= 2.0
    overbought = rsi_v >= 70.0
    oversold = rsi_v <= 30.0

    label = f"trend_{trend}|vol_{volatility}" + ("|anomaly" if anomaly else "")
    reasons = [
        f"sma20 vs sma50 gap {gap:+.2f}% and 30d momentum {mom30:+.2f}% -> trend {trend}",
        f"20d annualised volatility {vol:.1f}% -> {volatility} volatility regime",
        f"last-return z-score {z:+.2f}" + (" -> anomaly flagged" if anomaly else " -> no anomaly"),
        f"RSI14 {rsi_v:.1f}" + (" (overbought)" if overbought else " (oversold)" if oversold else ""),
    ]
    return {
        "label": label, "trend": trend, "volatility": volatility, "anomaly": anomaly,
        "overbought": overbought, "oversold": oversold, "reasons": reasons,
        "price_source": "simulated", "note": "rule-based deterministic classification, not a forecast",
    }


def regime_for(conn, symbol: str, days: int = 180) -> Dict:
    from .features import feature_vector
    f = feature_vector(conn, symbol, days)
    r = classify(f)
    r["symbol"] = f["symbol"]
    r["features"] = f
    return r
