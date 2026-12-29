"""Deterministic feature computation over the simulated market data provider.

No look-ahead: every feature at day t uses only candles with date <= t.
"""

from __future__ import annotations

import math
from typing import Dict, List

from ..marketdata import SimulatedMarketData

FEATURE_NAMES = ["momentum_10d", "momentum_30d", "rsi14_scaled", "sma_gap_pct", "vol20_annualised_pct"]


def candles(conn, symbol: str, days: int = 180) -> List[dict]:
    return SimulatedMarketData(conn).get_candles(symbol, max(2, int(days)))


def sma(values: List[float], n: int) -> float:
    if not values:
        return 0.0
    window = values[-n:] if len(values) >= n else values
    return sum(window) / len(window)


def stdev(values: List[float]) -> float:
    if len(values) < 2:
        return 0.0
    m = sum(values) / len(values)
    var = sum((v - m) ** 2 for v in values) / (len(values) - 1)
    return math.sqrt(var)


def daily_returns(closes: List[float]) -> List[float]:
    return [(closes[i] / closes[i - 1] - 1.0) for i in range(1, len(closes)) if closes[i - 1] > 0]


def rsi(closes: List[float], period: int = 14) -> float:
    if len(closes) < period + 1:
        return 50.0
    gains, losses = [], []
    for i in range(len(closes) - period, len(closes)):
        delta = closes[i] - closes[i - 1]
        gains.append(max(delta, 0.0))
        losses.append(max(-delta, 0.0))
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def compute_features(closes: List[float]) -> Dict[str, float]:
    if len(closes) < 5:
        raise ValueError("not enough candles to compute features")
    last = closes[-1]
    sma20 = sma(closes, 20)
    sma50 = sma(closes, 50)
    rets = daily_returns(closes)
    vol20 = stdev(rets[-20:]) * math.sqrt(365.0) * 100.0 if len(rets) >= 2 else 0.0
    mom10 = (last / closes[-11] - 1.0) * 100.0 if len(closes) > 10 else 0.0
    mom30 = (last / closes[-31] - 1.0) * 100.0 if len(closes) > 30 else 0.0
    rsi14 = rsi(closes, 14)
    sma_gap = (sma20 / sma50 - 1.0) * 100.0 if sma50 > 0 else 0.0
    return {
        "last_price_minor": last,
        "sma20_minor": round(sma20, 2),
        "sma50_minor": round(sma50, 2),
        "sma_gap_pct": round(sma_gap, 4),
        "momentum_10d": round(mom10, 4),
        "momentum_30d": round(mom30, 4),
        "rsi14": round(rsi14, 2),
        "rsi14_scaled": round((rsi14 - 50.0) / 50.0, 4),
        "vol20_annualised_pct": round(vol20, 4),
        "zscore_last_return": round((rets[-1] / stdev(rets[-20:])) if len(rets) >= 2 and stdev(rets[-20:]) > 0 else 0.0, 4),
        "drawdown_from_60d_high_pct": round((last / max(closes[-60:]) - 1.0) * 100.0, 4),
        "candles_used": len(closes),
        "price_source": "simulated",
    }


def feature_row(closes: List[float], index: int) -> List[float]:
    """Feature vector at day `index` using only closes[:index+1] (no look-ahead)."""
    f = compute_features(closes[: index + 1])
    return [f["momentum_10d"], f["momentum_30d"], f["rsi14_scaled"], f["sma_gap_pct"], f["vol20_annualised_pct"]]


def feature_vector(conn, symbol: str, days: int = 180) -> dict:
    cs = candles(conn, symbol, days)
    closes = [float(c["price_minor"]) for c in cs]
    f = compute_features(closes)
    f["symbol"] = str(symbol).upper()
    f["feature_names"] = list(FEATURE_NAMES)
    f["as_of"] = cs[-1]["date"] if cs else ""
    return f
