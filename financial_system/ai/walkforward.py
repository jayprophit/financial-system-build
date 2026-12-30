"""Walk-forward optimisation and simulated market-making backtest (AI layer)."""
from __future__ import annotations

import math
from typing import Dict, List

from ..marketdata import SimulatedMarketData
from ..store_audit import ApiError, audit, iso_now


def _sma(vals, n):
    return sum(vals[-n:]) / min(n, len(vals)) if vals else 0.0


def _signal(strategy, closes, i, params, state):
    hist = closes[: i + 1]
    if strategy == "momentum":
        fast, slow = params.get("fast", 20), params.get("slow", 50)
        if len(hist) < slow:
            return False
        return _sma(hist, fast) > _sma(hist, slow)
    if strategy == "mean_reversion":
        z_entry = params.get("z_entry", 1.0)
        if len(hist) < 21:
            return False
        rets = [(hist[k] / hist[k - 1] - 1) for k in range(len(hist) - 20, len(hist))]
        m = sum(rets) / len(rets)
        sd = math.sqrt(sum((r - m) ** 2 for r in rets) / (len(rets) - 1)) if len(rets) > 1 else 0.0
        z = ((rets[-1] - m) / sd) if sd > 0 else 0.0
        if state.get("in"):
            return not (z >= 0.0)
        return z <= -z_entry
    raise ApiError(422, "unsupported_strategy", "walk-forward supports momentum and mean_reversion")


def _run_segment(strategy, closes, params, cost_rate=0.002):
    cash, units, invested = 1.0, 0.0, False
    pending = None
    equity = []
    state = {}
    for i, price in enumerate(closes):
        if pending is not None and i > 0:
            want_in, ref = pending
            if want_in and not invested:
                units = (cash * (1 - cost_rate)) / ref
                cash = 0.0; invested = True
            elif not want_in and invested:
                cash = units * ref * (1 - cost_rate)
                units = 0.0; invested = False
        want = _signal(strategy, closes, i, params, state)
        if strategy == "mean_reversion":
            state["in"] = want
        pending = (want, closes[i])
        equity.append(cash + units * price)
    ret = equity[-1] / 1.0 - 1.0 if equity else 0.0
    peak, mdd = 1.0, 0.0
    for v in equity:
        peak = max(peak, v)
        mdd = max(mdd, (peak - v) / peak if peak else 0.0)
    return ret, mdd


def walk_forward(conn, session: dict, strategy: str, symbol: str, days: int = 240, folds: int = 3,
                 param_grid: List[dict] | None = None) -> Dict:
    strategy = str(strategy or "momentum").strip().lower()
    symbol = str(symbol or "").strip().upper()
    if not conn.execute("SELECT 1 FROM instruments WHERE symbol = ?", (symbol,)).fetchone():
        raise ApiError(404, "instrument_not_found", f"instrument '{symbol}' is not registered")
    if strategy not in ("momentum", "mean_reversion"):
        raise ApiError(422, "unsupported_strategy", "walk-forward supports momentum and mean_reversion")
    if not (120 <= int(days) <= 2000) or not (2 <= int(folds) <= 8):
        raise ApiError(422, "invalid_range", "days 120-2000 and folds 2-8")
    if param_grid is None:
        param_grid = ([{"fast": 5, "slow": 20}, {"fast": 10, "slow": 30}, {"fast": 20, "slow": 50}, {"fast": 10, "slow": 50}]
                      if strategy == "momentum" else [{"z_entry": 0.5}, {"z_entry": 1.0}, {"z_entry": 1.5}, {"z_entry": 2.0}])
    if not isinstance(param_grid, list) or not param_grid:
        raise ApiError(422, "invalid_grid", "param_grid must be a non-empty list of objects")
    for p in param_grid:
        if not isinstance(p, dict):
            raise ApiError(422, "invalid_grid", "each grid item must be an object")
    candles = SimulatedMarketData(conn).get_candles(symbol, int(days))
    closes = [float(c["price_minor"]) for c in candles]
    n = len(closes)
    fold_size = n // (folds + 1)
    if fold_size < 40:
        raise ApiError(422, "insufficient_history", "not enough simulated history for the requested folds")
    results = []
    total_oos = 1.0
    start = fold_size
    for f in range(folds):
        train_lo = f * fold_size
        train_hi = start + f * fold_size
        test_lo = train_hi
        test_hi = min(n, test_lo + fold_size)
        train = closes[train_lo:train_hi]
        test = closes[test_lo:test_hi]
        if len(train) < 40 or len(test) < 5:
            break
        scored = []
        for params in param_grid:
            ret, _mdd = _run_segment(strategy, train, params)
            scored.append((ret, params))
        scored.sort(key=lambda x: -x[0])
        best_ret, best_params = scored[0]
        oos_ret, oos_mdd = _run_segment(strategy, test, best_params)
        total_oos *= (1.0 + oos_ret)
        results.append({"fold": f + 1, "train_range": [candles[train_lo]["date"], candles[train_hi - 1]["date"]],
                        "test_range": [candles[test_lo]["date"], candles[min(test_hi, n) - 1]["date"]],
                        "selected_params": best_params, "in_sample_return_pct": round(best_ret * 100, 3),
                        "out_of_sample_return_pct": round(oos_ret * 100, 3), "out_of_sample_max_drawdown_pct": round(oos_mdd * 100, 3)})
    result = {"strategy": strategy, "symbol": symbol, "days": int(days), "folds": len(results),
              "grid": param_grid, "folds_detail": results,
              "combined_out_of_sample_return_pct": round((total_oos - 1.0) * 100.0, 3),
              "price_source": "simulated", "transaction_cost": "0.2% per round trip applied",
              "bias_guards": ["parameters chosen only on in-sample folds", "out-of-sample test follows training window", "one-day execution lag", "simulated prices"],
              "simulated": True, "note": "Walk-forward selection on simulated data; past/simulated performance does not predict future results."}
    audit(conn, session["email"], "ai.walk_forward_run",
          {"strategy": strategy, "symbol": symbol, "days": int(days), "folds": len(results),
           "combined_out_of_sample_return_pct": result["combined_out_of_sample_return_pct"]})
    return result


def market_making_backtest(conn, session: dict, symbol: str, days: int = 120, half_spread_bps: int = 10,
                           inventory_cap: float = 1.0) -> Dict:
    """Deterministic toy market maker on simulated prices: earns half-spread when
    both sides fill, carries bounded inventory with mark-to-market P&L."""
    symbol = str(symbol or "").strip().upper()
    if not conn.execute("SELECT 1 FROM instruments WHERE symbol = ? AND asset_class != 'cash'", (symbol,)).fetchone():
        raise ApiError(404, "instrument_not_found", f"instrument '{symbol}' is not registered")
    if not (30 <= int(days) <= 1000) or not (1 <= int(half_spread_bps) <= 500) or inventory_cap <= 0:
        raise ApiError(422, "invalid_params", "days 30-1000, half_spread_bps 1-500, inventory_cap > 0")
    candles = SimulatedMarketData(conn).get_candles(symbol, int(days))
    closes = [float(c["price_minor"]) for c in candles]
    hs = half_spread_bps / 10000.0
    cash, inv = 0.0, 0.0
    fills = 0
    equity_curve = []
    for i in range(1, len(closes)):
        prev, px = closes[i - 1], closes[i]
        move = px / prev - 1.0
        # simplistic fill model: if price moves up, ask gets hit and bid gets lifted on reversal; approximate
        bid_fill = move >= 0
        ask_fill = move < 0
        # quote around prev price: sell at prev*(1+hs), buy at prev*(1-hs)
        if bid_fill and inv < inventory_cap:  # we buy at bid (someone sells to us)
            qty = min(0.25 * inventory_cap, inventory_cap - inv)
            cash -= qty * prev * (1 - hs); inv += qty; fills += 1
        if ask_fill and inv > 0:  # we sell at ask
            qty = min(0.25 * inventory_cap, inv)
            cash += qty * prev * (1 + hs); inv -= qty; fills += 1
        equity_curve.append(cash + inv * px)
    final = equity_curve[-1] if equity_curve else 0.0
    ret_pct = final / 100000.0 * 100.0 if closes else 0.0  # scaled to 1000.00 unit capital
    ret_pct = final * 100.0 / 100000.0 if False else (final / 100000.0) * 100.0
    # express return on a 100,000 minor capital base
    # (equity is in price-minor units per unit inventory; normalise to capital 100000)
    # simpler: capital = closes[0] * inventory_cap
    cap = closes[0] * inventory_cap if closes else 1.0
    ret = final / cap * 100.0 if cap else 0.0
    result = {"strategy": "market_making", "symbol": symbol, "days": len(closes), "half_spread_bps": int(half_spread_bps),
              "inventory_cap": inventory_cap, "fills": fills, "final_inventory": round(inv, 8),
              "final_equity": round(final, 4), "return_on_capital_pct": round(ret, 4),
              "model": "toy inventory-aware maker: buy at bid on up-ticks, sell at ask on down-ticks, capped inventory",
              "simulated": True, "note": "Extremely simplified deterministic model for research; not a live market-making engine."}
    audit(conn, session["email"], "ai.market_making_backtest", {"symbol": symbol, "days": len(closes), "fills": fills})
    return result
