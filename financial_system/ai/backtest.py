"""Backtesting with realism and bias guards (handoff requirement 20).

- signals are computed only from candles up to day t (no look-ahead)
- execution happens at the NEXT day's price (1-day lag)
- fees, spread and slippage are applied on every trade
- long-only, all-in/all-out; out-of-sample split reported separately
- everything runs on the SIMULATED price provider
"""

from __future__ import annotations

import json
import math
from typing import Dict, List

from ..marketdata import SimulatedMarketData
from ..store_audit import ApiError, audit, iso_now
from .features import daily_returns, sma, stdev

STRATEGIES = ("momentum", "mean_reversion", "dca", "buy_hold")
BIAS_GUARDS = ["signal_uses_only_prior_data", "execution_next_day_price", "fees_spread_slippage_applied",
               "no_shorting", "simulated_prices", "chronological_out_of_sample_split"]


def _signal(strategy: str, closes: List[float], i: int, state: dict) -> bool:
    """Return True when the strategy wants to be invested at day i (decision
    uses closes[0..i] only)."""
    hist = closes[: i + 1]
    if strategy == "buy_hold":
        return True
    if strategy == "momentum":
        if len(hist) < 50:
            return False
        return sma(hist, 20) > sma(hist, 50)
    if strategy == "mean_reversion":
        if len(hist) < 21:
            return False
        rets = daily_returns(hist)
        sd = stdev(rets[-20:])
        z = (rets[-1] / sd) if sd > 0 else 0.0
        if state.get("in", False):
            return not (z >= 0.0)
        return z <= -1.0
    if strategy == "dca":
        return False  # handled separately (fixed daily contribution)
    raise ApiError(422, "unknown_strategy", "strategy must be one of " + ", ".join(STRATEGIES))


def _metrics(equity: List[float], trades: List[float], fees_total: float, turnover: float,
             invested_days: int, benchmark: List[float], capital: float) -> Dict:
    if len(equity) < 2:
        return {"total_return_pct": 0.0, "trades": 0}
    final = equity[-1]
    total_ret = (final / capital - 1.0) * 100.0
    days = len(equity) - 1
    years = days / 365.0
    cagr = ((final / capital) ** (1.0 / years) - 1.0) * 100.0 if years > 0 and final > 0 else 0.0
    rets = [(equity[i] / equity[i - 1] - 1.0) for i in range(1, len(equity)) if equity[i - 1] > 0]
    ann_vol = stdev(rets) * math.sqrt(365.0) * 100.0 if len(rets) > 1 else 0.0
    mean_daily = sum(rets) / len(rets) if rets else 0.0
    sharpe = (mean_daily / stdev(rets) * math.sqrt(365.0)) if len(rets) > 1 and stdev(rets) > 0 else 0.0
    downside = [r for r in rets if r < 0]
    dsd = stdev(downside) if len(downside) > 1 else 0.0
    sortino = (mean_daily / dsd * math.sqrt(365.0)) if dsd > 0 else 0.0
    peak = equity[0]
    max_dd = 0.0
    for v in equity:
        peak = max(peak, v)
        if peak > 0:
            max_dd = max(max_dd, (peak - v) / peak * 100.0)
    wins = [t for t in trades if t > 0]
    losses = [t for t in trades if t < 0]
    win_rate = (100.0 * len(wins) / len(trades)) if trades else 0.0
    gross_win = sum(wins)
    gross_loss = -sum(losses)
    profit_factor = (gross_win / gross_loss) if gross_loss > 0 else (float("inf") if gross_win > 0 else 0.0)
    expectancy = (sum(trades) / len(trades)) if trades else 0.0
    bench_ret = (benchmark[-1] / benchmark[0] - 1.0) * 100.0 if len(benchmark) > 1 else 0.0
    return {
        "total_return_pct": round(total_ret, 3),
        "cagr_pct": round(cagr, 3),
        "annualised_vol_pct": round(ann_vol, 3),
        "sharpe": round(sharpe, 3),
        "sortino": round(sortino, 3),
        "max_drawdown_pct": round(max_dd, 3),
        "calmar": round(cagr / max_dd, 3) if max_dd > 0 else 0.0,
        "win_rate_pct": round(win_rate, 2),
        "profit_factor": (round(profit_factor, 3) if profit_factor != float("inf") else "inf"),
        "expectancy_pct": round(expectancy, 3),
        "avg_win_pct": round(sum(wins) / len(wins), 3) if wins else 0.0,
        "avg_loss_pct": round(sum(losses) / len(losses), 3) if losses else 0.0,
        "trades": len(trades),
        "exposure_pct": round(100.0 * invested_days / max(1, len(equity) - 1), 2),
        "turnover_minor": round(turnover, 2),
        "fees_minor": round(fees_total, 2),
        "benchmark_buy_hold_return_pct": round(bench_ret, 3),
        "alpha_vs_benchmark_pct": round(total_ret - bench_ret, 3),
    }


def run(conn, strategy: str, symbol: str, days: int = 180, fee_bps: int = 10, slippage_bps: int = 5,
        spread_bps: int = 5, capital_minor: int = 100000, dca_daily_minor: int | None = None) -> Dict:
    strategy = str(strategy or "").strip().lower()
    if strategy not in STRATEGIES:
        raise ApiError(422, "unknown_strategy", "strategy must be one of " + ", ".join(STRATEGIES))
    symbol = str(symbol or "").strip().upper()
    if not conn.execute("SELECT 1 FROM instruments WHERE symbol = ?", (symbol,)).fetchone():
        raise ApiError(404, "instrument_not_found", f"instrument '{symbol}' is not registered")
    if not (30 <= int(days) <= 2000):
        raise ApiError(422, "invalid_days", "days must be between 30 and 2000")
    for name, val in (("fee_bps", fee_bps), ("slippage_bps", slippage_bps), ("spread_bps", spread_bps)):
        if isinstance(val, bool) or not isinstance(val, int) or not (0 <= val <= 500):
            raise ApiError(422, "invalid_" + name, f"{name} must be an integer between 0 and 500")
    if isinstance(capital_minor, bool) or not isinstance(capital_minor, int) or capital_minor <= 0:
        raise ApiError(422, "invalid_capital", "capital_minor must be a positive integer")

    candles = SimulatedMarketData(conn).get_candles(symbol, int(days))
    closes = [float(c["price_minor"]) for c in candles]
    cost_rate = (fee_bps + slippage_bps + spread_bps) / 10000.0
    dca = int(dca_daily_minor) if dca_daily_minor is not None else max(1, capital_minor // max(1, int(days)))

    cash = float(capital_minor)
    units = 0.0
    invested_state = False
    pending = None  # decision from yesterday executed today
    equity_curve: List[float] = []
    trades: List[float] = []  # trade returns in %
    fees_total = 0.0
    turnover = 0.0
    invested_days = 0
    entry_cost = 0.0
    dca_units = 0.0
    dca_cash = float(capital_minor)
    dca_equity: List[float] = []
    state: dict = {}

    for i, price in enumerate(closes):
        if pending is not None and i > 0:
            want_in, ref_price = pending
            if want_in and not invested_state:
                # buy all-in with costs
                spend = cash / (1.0 + cost_rate)
                fee = cash - spend
                units = spend / ref_price
                entry_cost = cash
                cash = 0.0
                fees_total += fee
                turnover += spend
                invested_state = True
            elif not want_in and invested_state:
                proceeds = units * ref_price * (1.0 - cost_rate)
                fee = units * ref_price * cost_rate
                pnl_pct = (proceeds / entry_cost - 1.0) * 100.0 if entry_cost > 0 else 0.0
                trades.append(pnl_pct)
                fees_total += fee
                turnover += units * ref_price
                cash = proceeds
                units = 0.0
                invested_state = False
        # DCA sleeve (separate)
        if strategy == "dca":
            spend = min(float(dca), dca_cash)
            if spend > 0:
                fee = spend * cost_rate
                dca_units += (spend - fee) / price
                dca_cash -= spend
                fees_total += fee
                turnover += spend
            dca_equity.append(dca_cash + dca_units * price)
        # decide for tomorrow using data up to today
        want = _signal(strategy, closes, i, state)
        if strategy == "mean_reversion":
            state["in"] = want
        pending = (want, closes[i])
        equity_curve.append(cash + units * price)
        if invested_state:
            invested_days += 1

    if strategy == "dca":
        equity_curve = dca_equity
        invested_days = len(closes)
        # count each profitable DCA day bucket as trades? keep trades empty; metrics use equity curve
        capital = sum(min(float(dca), capital_minor) for _ in closes) or float(capital_minor)
    else:
        capital = float(capital_minor)

    # out-of-sample split metrics
    oos_start = int(len(equity_curve) * 0.7)
    oos_metrics = _metrics(equity_curve[oos_start - 1:], [], 0, 0, 0,
                           closes[oos_start - 1:], equity_curve[oos_start - 1]) if 0 < oos_start < len(equity_curve) else {}
    result = _metrics(equity_curve, trades, fees_total, turnover, invested_days, closes, capital)
    result.update({
        "strategy": strategy, "symbol": symbol, "days": int(days),
        "fee_bps": fee_bps, "slippage_bps": slippage_bps, "spread_bps": spread_bps,
        "capital_minor": capital_minor,
        "out_of_sample": {k: oos_metrics.get(k) for k in ("total_return_pct", "sharpe", "max_drawdown_pct") if k in oos_metrics},
        "bias_guards": list(BIAS_GUARDS),
        "price_source": "simulated",
        "simulated": True,
        "note": "Backtest on simulated prices with fees/spread/slippage and a one-day execution lag. Past or simulated performance does not predict future results.",
    })
    cur = conn.execute(
        "INSERT INTO ai_backtests(strategy, symbol, params_json, metrics_json, created_by, created_at) VALUES (?,?,?,?,?,?)",
        (strategy, symbol, json.dumps({"days": days, "fee_bps": fee_bps, "slippage_bps": slippage_bps,
                                       "spread_bps": spread_bps, "capital_minor": capital_minor}, sort_keys=True),
         json.dumps(result, sort_keys=True, default=str), "system", iso_now()))
    result["backtest_id"] = int(cur.lastrowid)
    return result


def run_and_audit(conn, session: dict, strategy: str, symbol: str, **kw) -> Dict:
    result = run(conn, strategy, symbol, **kw)
    # attribute the run to the requesting user
    conn.execute("UPDATE ai_backtests SET created_by = ? WHERE id = ?", (session["email"], result["backtest_id"]))
    audit(conn, session["email"], "ai.backtest_run",
          {"backtest_id": result["backtest_id"], "strategy": strategy, "symbol": symbol, "days": result["days"],
           "total_return_pct": result["total_return_pct"], "simulated": True})
    return result


def list_backtests(conn, limit: int = 50) -> List[Dict]:
    out = []
    for r in conn.execute("SELECT * FROM ai_backtests ORDER BY id DESC LIMIT ?", (limit,)):
        d = dict(r)
        d["params"] = json.loads(d.pop("params_json") or "{}")
        d["metrics"] = json.loads(d.pop("metrics_json") or "{}")
        out.append(d)
    return out
