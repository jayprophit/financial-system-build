"""Benchmark-driven analytics: order book, bonds, options, risk, stress, FIRE, screener.

Abstracted from patterns seen in OpenBB, QuantLib, pyfolio, Ghostfolio,
PyPortfolioOpt/cvxportfolio and broker/exchange APIs (see benchmarks/COMPETITIVE_BENCHMARK.md).

Everything is deterministic, standard-library only, and runs on SIMULATED
market data. Analytics output is educational / indicative, not advice.
"""

from __future__ import annotations

import math
from typing import Dict, List

from .marketdata import SimulatedMarketData
from .store_audit import ApiError


# ------------------------------------------------------------------ helpers
def _f(value, name: str, lo: float | None = None, hi: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ApiError(422, "invalid_" + name, f"{name} must be a number")
    v = float(value)
    if not math.isfinite(v):
        raise ApiError(422, "invalid_" + name, f"{name} must be finite")
    if lo is not None and v < lo:
        raise ApiError(422, "invalid_" + name, f"{name} must be >= {lo}")
    if hi is not None and v > hi:
        raise ApiError(422, "invalid_" + name, f"{name} must be <= {hi}")
    return v


# ------------------------------------------------------------- order book
def order_book(conn, symbol: str, depth: int = 10) -> Dict:
    from .adapters import SimulatedExchangeAdapter
    symbol = str(symbol or "").strip().upper()
    if not conn.execute("SELECT 1 FROM instruments WHERE symbol = ?", (symbol,)).fetchone():
        raise ApiError(404, "instrument_not_found", f"instrument '{symbol}' is not registered")
    depth = max(1, min(int(depth), 20))
    adapter = SimulatedExchangeAdapter(SimulatedMarketData(conn))
    book = adapter.get_orderbook(symbol, depth)
    bid = book["bids"][0]["price_minor"] if book["bids"] else 0
    ask = book["asks"][0]["price_minor"] if book["asks"] else 0
    book["best_bid_minor"] = bid
    book["best_ask_minor"] = ask
    book["spread_minor"] = ask - bid
    book["mid_minor"] = (ask + bid) // 2 if ask and bid else 0
    book["note"] = "simulated order book from the offline sandbox adapter — not a live venue"
    return book


# --------------------------------------------------------------------- bonds
def bond_price(face: float, coupon_rate_pct: float, years: float, yield_pct: float, freq: int = 2) -> float:
    """Clean price per 100 of face for a bullet bond, discounted at `freq` coupons/year."""
    if freq not in (1, 2, 4, 12):
        raise ApiError(422, "invalid_frequency", "frequency must be 1, 2, 4 or 12 (coupons per year)")
    n = max(1, int(round(years * freq)))
    y = yield_pct / 100.0 / freq
    c = face * (coupon_rate_pct / 100.0) / freq
    if abs(y) < 1e-12:
        return c * n + face
    price = sum(c / ((1 + y) ** t) for t in range(1, n + 1)) + face / ((1 + y) ** n)
    return price


def bond_analytics(face: float, coupon_rate_pct: float, years: float, yield_pct: float,
                   freq: int = 2, accrued_days: int = 0, price: float | None = None) -> Dict:
    """Bond price/yield/duration/convexity/DV01. If `price` is given, solve for YTM."""
    face = _f(face, "face", 1.0, 1e12)
    coupon_rate_pct = _f(coupon_rate_pct, "coupon_rate_pct", 0.0, 100.0)
    years = _f(years, "years", 0.01, 100.0)
    yield_pct = _f(yield_pct, "yield_pct", -20.0, 100.0)
    accrued_days = int(_f(accrued_days, "accrued_days", 0, 366))
    if freq not in (1, 2, 4, 12):
        raise ApiError(422, "invalid_frequency", "frequency must be 1, 2, 4 or 12")
    n = max(1, int(round(years * freq)))
    c = face * (coupon_rate_pct / 100.0) / freq
    solved_ytm = None
    if price is not None:
        target = _f(price, "price", 0.01, 1e12)
        lo, hi = -0.5, 5.0  # ytm fraction bounds (-50% .. +500%)
        ytm = None
        f_lo = bond_price(face, coupon_rate_pct, years, lo * 100.0, freq) - target
        for _ in range(200):
            mid = (lo + hi) / 2.0
            f_mid = bond_price(face, coupon_rate_pct, years, mid * 100.0, freq) - target
            if abs(f_mid) < 1e-9 * max(1.0, target):
                ytm = mid * 100.0
                break
            if (f_lo > 0) == (f_mid > 0):
                lo, f_lo = mid, f_mid
            else:
                hi = mid
        if ytm is None:
            ytm = (lo + hi) / 2.0 * 100.0
        solved_ytm = round(ytm, 4)
        yield_used = ytm
    else:
        yield_used = yield_pct
    clean = bond_price(face, coupon_rate_pct, years, yield_used, freq)
    accrued = c * (accrued_days / (360.0 / freq)) if accrued_days else 0.0
    dirty = clean + accrued
    y = yield_used / 100.0 / freq
    # cash-flow weighted Macaulay duration in years, modified duration, convexity
    pv_total = 0.0
    mac_num = 0.0
    conv_num = 0.0
    for t in range(1, n + 1):
        cf = c + (face if t == n else 0.0)
        disc = 1.0 / ((1 + y) ** t)
        pv = cf * disc
        pv_total += pv
        mac_num += t * pv
        conv_num += t * (t + 1) * pv
    mac_periods = mac_num / pv_total if pv_total else 0.0
    mac_years = mac_periods / freq
    mod_years = mac_years / (1 + y) if (1 + y) != 0 else 0.0
    convexity = conv_num / (pv_total * (freq ** 2)) if pv_total else 0.0
    dv01 = -mod_years * clean * 0.0001
    return {
        "inputs": {"face": face, "coupon_rate_pct": coupon_rate_pct, "years": years, "yield_pct": round(yield_used, 4),
                   "frequency": freq, "accrued_days": accrued_days},
        "price_per_100": round(clean / face * 100.0, 4),
        "clean_price": round(clean, 6),
        "accrued_interest_minor": round(accrued, 6),
        "dirty_price": round(dirty, 6),
        "ytm_pct": solved_ytm if solved_ytm is not None else round(yield_pct, 4),
        "macauley_duration_years": round(mac_years, 5),
        "modified_duration_years": round(mod_years, 5),
        "convexity": round(convexity, 5),
        "dv01_minor_per_1bp": round(dv01, 6),
        "day_count": "30/360 for accrued interest; discrete compounding at coupon frequency",
        "note": "Analytical values on stated inputs; not a quote and not advice.",
    }


# ------------------------------------------------------------------- options
def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _norm_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def black_scholes(spot: float, strike: float, t_years: float, rate: float, vol: float, option_type: str = "call") -> Dict:
    spot = _f(spot, "spot", 1e-9)
    strike = _f(strike, "strike", 1e-9)
    t_years = _f(t_years, "t_years", 1e-6, 50.0)
    rate = _f(rate, "rate", -0.2, 1.0)
    vol = _f(vol, "vol", 1e-6, 5.0)
    option_type = str(option_type or "call").strip().lower()
    if option_type not in ("call", "put"):
        raise ApiError(422, "invalid_option_type", "option_type must be call or put")
    d1 = (math.log(spot / strike) + (rate + 0.5 * vol * vol) * t_years) / (vol * math.sqrt(t_years))
    d2 = d1 - vol * math.sqrt(t_years)
    disc = math.exp(-rate * t_years)
    if option_type == "call":
        price = spot * _norm_cdf(d1) - strike * disc * _norm_cdf(d2)
        delta = _norm_cdf(d1)
        theta = (-spot * _norm_pdf(d1) * vol / (2 * math.sqrt(t_years)) - rate * strike * disc * _norm_cdf(d2)) / 365.0
        rho = strike * t_years * disc * _norm_cdf(d2) / 100.0
    else:
        price = strike * disc * _norm_cdf(-d2) - spot * _norm_cdf(-d1)
        delta = _norm_cdf(d1) - 1.0
        theta = (-spot * _norm_pdf(d1) * vol / (2 * math.sqrt(t_years)) + rate * strike * disc * _norm_cdf(-d2)) / 365.0
        rho = -strike * t_years * disc * _norm_cdf(-d2) / 100.0
    gamma = _norm_pdf(d1) / (spot * vol * math.sqrt(t_years))
    vega = spot * _norm_pdf(d1) * math.sqrt(t_years) / 100.0
    return {"price": max(price, 0.0), "delta": delta, "gamma": gamma, "vega_per_1pct": vega,
            "theta_per_day": theta, "rho_per_1pct": rho, "d1": d1, "d2": d2}


def option_analytics(spot: float, strike: float, t_years: float, rate_pct: float, vol_pct: float,
                     option_type: str = "call", market_price: float | None = None) -> Dict:
    rate = rate_pct / 100.0 if abs(rate_pct) > 1.5 else rate_pct
    vol = vol_pct / 100.0 if vol_pct > 3.0 else vol_pct
    bs = black_scholes(spot, strike, t_years, rate, vol, option_type)
    implied = None
    if market_price is not None:
        target = _f(market_price, "market_price", 1e-9)
        lo, hi = 0.0001, 5.0
        for _ in range(120):
            mid = (lo + hi) / 2.0
            p = black_scholes(spot, strike, t_years, rate, mid, option_type)["price"]
            if abs(p - target) < 1e-8 * max(1.0, target):
                break
            if p < target:
                lo = mid
            else:
                hi = mid
        implied = round((lo + hi) / 2.0 * 100.0, 4)
    return {
        "model": "Black-Scholes (European, continuous dividend yield 0)",
        "option_type": option_type,
        "inputs": {"spot": spot, "strike": strike, "t_years": t_years, "rate_pct": round(rate * 100.0, 4),
                   "vol_pct": round(vol * 100.0, 4), "market_price": market_price},
        "price": round(bs["price"], 6),
        "delta": round(bs["delta"], 6), "gamma": round(bs["gamma"], 8),
        "vega_per_1pct_vol": round(bs["vega_per_1pct"], 6),
        "theta_per_day": round(bs["theta_per_day"], 6),
        "rho_per_1pct_rate": round(bs["rho_per_1pct"], 6),
        "implied_vol_pct": implied,
        "note": "European option pricing on simulated/indicative inputs; not a tradeable quote.",
    }


# --------------------------------------------------------------- risk analytics
def _returns(closes: List[float]) -> List[float]:
    return [(closes[i] / closes[i - 1] - 1.0) for i in range(1, len(closes)) if closes[i - 1] > 0]


def correlation_matrix(conn, symbols: List[str] | None = None, days: int = 120) -> Dict:
    market = SimulatedMarketData(conn)
    if not symbols:
        symbols = [r["symbol"] for r in conn.execute("SELECT symbol FROM instruments WHERE enabled = 1 AND asset_class != 'cash' ORDER BY symbol")]
    series = {}
    for s in symbols:
        cs = market.get_candles(s, days)
        series[s] = _returns([float(c["price_minor"]) for c in cs])
    n = min(len(v) for v in series.values()) if series else 0
    series = {s: v[-n:] for s, v in series.items()}
    mat = {}
    for a in symbols:
        row = {}
        for b in symbols:
            xa, xb = series[a], series[b]
            ma = sum(xa) / n if n else 0.0
            mb = sum(xb) / n if n else 0.0
            cov = sum((xa[i] - ma) * (xb[i] - mb) for i in range(n)) / max(1, n - 1)
            sa = math.sqrt(sum((v - ma) ** 2 for v in xa) / max(1, n - 1))
            sb = math.sqrt(sum((v - mb) ** 2 for v in xb) / max(1, n - 1))
            row[b] = round(cov / (sa * sb), 4) if sa > 0 and sb > 0 else 0.0
        mat[a] = row
    return {"symbols": symbols, "lookback_days": n, "correlation": mat, "price_source": "simulated"}


def portfolio_risk(conn, days: int = 120) -> Dict:
    market = SimulatedMarketData(conn)
    rows = [dict(r) for r in conn.execute("SELECT * FROM positions ORDER BY symbol")]
    weights = []
    total = 0.0
    for p in rows:
        try:
            price = float(market.get_ticker(p["symbol"])["price_minor"])
        except ApiError:
            price = float(p["avg_cost_minor"])
        v = float(p["qty"]) * price
        weights.append((p["symbol"], v))
        total += v
    if not weights or total <= 0:
        return {"available": False, "note": "no open positions", "price_source": "simulated"}
    w = {s: v / total for s, v in weights}
    series = {}
    for s in w:
        cs = market.get_candles(s, days)
        series[s] = _returns([float(c["price_minor"]) for c in cs])
    n = min(len(v) for v in series.values())
    port_rets = []
    for i in range(n):
        r = 0.0
        for s in w:
            r += w[s] * series[s][i]
        port_rets.append(r)
    srt = sorted(port_rets)

    def var_at(pct: float) -> float:
        idx = max(0, min(len(srt) - 1, int(math.floor((1.0 - pct) * len(srt)))))
        return max(0.0, -srt[idx] * 100.0)

    var95 = var_at(0.95)
    var99 = var_at(0.99)
    tail = [r for r in srt if -r * 100.0 >= var95]
    cvar95 = (sum(-r for r in tail) / len(tail)) * 100.0 if tail else var95
    mean_r = sum(port_rets) / len(port_rets)
    sd = math.sqrt(sum((r - mean_r) ** 2 for r in port_rets) / max(1, len(port_rets) - 1))
    return {
        "available": True, "lookback_days": n,
        "portfolio_value_minor": round(total, 2),
        "weights": {s: round(w[s] * 100.0, 2) for s in w},
        "daily_vol_pct": round(sd * 100.0, 3),
        "annualised_vol_pct": round(sd * math.sqrt(365.0) * 100.0, 3),
        "var95_1d_pct": round(var95, 3), "var99_1d_pct": round(var99, 3),
        "cvar95_1d_pct": round(max(cvar95, var95), 3),
        "var95_1d_minor": round(total * var95 / 100.0, 2),
        "method": "historical simulation with static current weights on simulated daily returns; ignores cash and correlations drift",
        "price_source": "simulated",
    }


def kelly_and_risk_of_ruin(conn) -> Dict:
    """Kelly fraction from realised round-trip sell P&L, plus gambler's ruin for a unit bet."""
    # Reuse FIFO attribution to get per-trade outcomes (approximate via filled sell orders vs avg cost at time?)
    # Simpler and deterministic: use ledger P&L per sell order by replaying filled orders FIFO.
    lots = {}
    outcomes = []
    for o in conn.execute("SELECT * FROM orders WHERE status='filled' ORDER BY id"):
        sym, side, qty, price, fee = o["symbol"], o["side"], float(o["qty"]), float(o["filled_price_minor"]), float(o["fee_minor"] or 0)
        q = lots.setdefault(sym, [])
        if side == "buy":
            q.append([qty, price, fee / max(qty, 1e-12)])
        else:
            remaining, cost, fees = qty, 0.0, 0.0
            while remaining > 1e-12 and q:
                lot = q[0]
                take = min(remaining, lot[0])
                cost += take * lot[1]
                fees += take * lot[2]
                lot[0] -= take
                remaining -= take
                if lot[0] <= 1e-12:
                    q.pop(0)
            pnl = qty * price - cost - fees - fee
            if cost > 0:
                outcomes.append(pnl / cost)
    wins = [r for r in outcomes if r > 0]
    losses = [r for r in outcomes if r < 0]
    n = len(outcomes)
    if n == 0:
        return {"available": False, "trades": 0, "note": "no realised round-trip trades yet"}
    win_rate = len(wins) / n
    avg_win = sum(wins) / len(wins) if wins else 0.0
    avg_loss = abs(sum(losses) / len(losses)) if losses else 0.0
    payoff = (avg_win / avg_loss) if avg_loss > 0 else None
    kelly = (win_rate - (1 - win_rate) / payoff) if payoff and payoff > 0 else None
    # gambler's ruin: probability of losing everything starting with 1 unit, win prob p, even-money bet
    p = win_rate
    ruin = 1.0 if p <= 0.5 else ((1 - p) / p)
    return {
        "available": True, "trades": n,
        "win_rate": round(win_rate, 4), "avg_win_pct": round(avg_win * 100.0, 3),
        "avg_loss_pct": round(avg_loss * 100.0, 3) if avg_loss else 0.0,
        "payoff_ratio": round(payoff, 4) if payoff else None,
        "kelly_fraction": round(max(0.0, min(1.0, kelly)), 4) if kelly is not None else None,
        "half_kelly_fraction": round(max(0.0, min(1.0, kelly)) / 2.0, 4) if kelly is not None else None,
        "risk_of_ruin_unit_bankroll": round(ruin, 4),
        "method": "Kelly fraction from realised FIFO trade outcomes; risk of ruin for a 1-unit bankroll with even-money unit bets",
        "note": "Statistical illustration on simulated paper trades; not a recommendation to size positions this way.",
    }


DEFAULT_SCENARIOS = [
    {"name": "crypto_crash", "label": "Crypto -30%", "shocks": {"crypto": -30.0}},
    {"name": "equity_selloff", "label": "Equities/ETFs -15%", "shocks": {"etf": -15.0, "bond": -3.0}},
    {"name": "rate_shock", "label": "Rates +200bp (bonds -8%, equities -6%)", "shocks": {"bond": -8.0, "etf": -6.0}},
    {"name": "risk_off", "label": "Risk-off: crypto -40%, ETF -20%, bond +2%", "shocks": {"crypto": -40.0, "etf": -20.0, "bond": 2.0}},
]


def stress_test(conn, shocks: Dict[str, float] | None = None, scenario: str | None = None) -> Dict:
    market = SimulatedMarketData(conn)
    if shocks is None:
        if scenario:
            match = next((s for s in DEFAULT_SCENARIOS if s["name"] == scenario), None)
            if not match:
                raise ApiError(422, "unknown_scenario", "scenario must be one of " + ", ".join(s["name"] for s in DEFAULT_SCENARIOS))
            shocks = match["shocks"]
        else:
            shocks = {}
    clean = {}
    for k, v in (shocks or {}).items():
        key = str(k).strip().lower()
        if key not in ("crypto", "etf", "bond", "cash"):
            raise ApiError(422, "invalid_shock", f"shock class '{k}' must be crypto, etf, bond or cash")
        clean[key] = _f(v, "shock", -100.0, 500.0)
    rows = []
    total_impact = 0.0
    positions = [dict(r) for r in conn.execute("SELECT * FROM positions ORDER BY symbol")]
    for p in positions:
        inst = conn.execute("SELECT asset_class FROM instruments WHERE symbol = ?", (p["symbol"],)).fetchone()
        aclass = inst["asset_class"] if inst else "unknown"
        try:
            price = float(market.get_ticker(p["symbol"])["price_minor"])
        except ApiError:
            price = float(p["avg_cost_minor"])
        value = float(p["qty"]) * price
        shock = clean.get(aclass, 0.0)
        impact = value * shock / 100.0
        total_impact += impact
        rows.append({"symbol": p["symbol"], "asset_class": aclass, "value_minor": round(value, 2),
                     "shock_pct": shock, "impact_minor": round(impact, 2)})
    total_val = sum(r["value_minor"] for r in rows)
    return {"shocks_pct": clean, "positions": rows, "positions_value_minor": round(total_val, 2),
            "estimated_impact_minor": round(total_impact, 2),
            "impact_pct_of_positions": round(total_impact / total_val * 100.0, 2) if total_val > 0 else 0.0,
            "price_source": "simulated", "note": "Static first-order shock on current positions; no correlation, liquidity, convexity or cash effect."}


# ------------------------------------------------------------------- FIRE
def fire_projection(current_minor: int, monthly_contribution_minor: int, annual_return_pct: float,
                    annual_spend_minor: int, withdrawal_rate_pct: float = 4.0, inflation_pct: float = 2.5) -> Dict:
    if isinstance(current_minor, bool) or not isinstance(current_minor, int) or current_minor < 0:
        raise ApiError(422, "invalid_current", "current_minor must be a non-negative integer")
    if isinstance(monthly_contribution_minor, bool) or not isinstance(monthly_contribution_minor, int) or monthly_contribution_minor < 0:
        raise ApiError(422, "invalid_monthly_contribution", "monthly_contribution_minor must be a non-negative integer")
    if isinstance(annual_spend_minor, bool) or not isinstance(annual_spend_minor, int) or annual_spend_minor < 0:
        raise ApiError(422, "invalid_annual_spend", "annual_spend_minor must be a non-negative integer")
    annual_return_pct = _f(annual_return_pct, "annual_return_pct", -20.0, 50.0)
    withdrawal_rate_pct = _f(withdrawal_rate_pct, "withdrawal_rate_pct", 0.1, 20.0)
    inflation_pct = _f(inflation_pct, "inflation_pct", 0.0, 20.0)
    target = annual_spend_minor / (withdrawal_rate_pct / 100.0) if withdrawal_rate_pct > 0 else 0.0
    if target <= 0:
        return {"available": False, "note": "target is zero"}
    monthly_r = (1.0 + annual_return_pct / 100.0) ** (1.0 / 12.0) - 1.0
    balance = float(current_minor)
    months = 0
    reachable = current_minor >= target
    while balance < target and months < 1200:
        balance = balance * (1.0 + monthly_r) + monthly_contribution_minor
        months += 1
    if balance >= target and not reachable:
        reachable = True
    months_to_target = months if reachable else None
    infl_target = target * ((1.0 + inflation_pct / 100.0) ** ((months or 0) / 12.0)) if months_to_target is not None else None
    return {
        "fi_number_minor": round(target, 2),
        "withdrawal_rate_pct": withdrawal_rate_pct,
        "current_minor": current_minor, "monthly_contribution_minor": monthly_contribution_minor,
        "annual_return_pct": annual_return_pct, "inflation_pct": inflation_pct,
        "months_to_fi": months_to_target,
        "years_to_fi": round(months_to_target / 12.0, 2) if months_to_target is not None else None,
        "projected_balance_at_fi_minor": round(balance, 2) if months_to_target is not None else None,
        "inflation_adjusted_target_at_fi_minor": round(infl_target, 2) if infl_target is not None else None,
        "simulated": True, "guaranteed": False,
        "note": "Deterministic projection at a constant return; real returns vary. Not advice and not a guarantee.",
    }


# ---------------------------------------------------------------- screener
def screener(conn, min_momentum_30d: float | None = None, max_vol_pct: float | None = None,
             rsi_min: float | None = None, rsi_max: float | None = None, limit: int = 20) -> Dict:
    from .ai.features import feature_vector
    rows = []
    for inst in conn.execute("SELECT symbol, name, asset_class, engine FROM instruments WHERE enabled = 1 AND asset_class != 'cash' ORDER BY symbol"):
        try:
            f = feature_vector(conn, inst["symbol"], 120)
        except Exception:  # noqa: BLE001
            continue
        row = {"symbol": inst["symbol"], "name": inst["name"], "asset_class": inst["asset_class"],
               "momentum_30d": f["momentum_30d"], "momentum_10d": f["momentum_10d"],
               "vol20_annualised_pct": f["vol20_annualised_pct"], "rsi14": f["rsi14"],
               "sma_gap_pct": f["sma_gap_pct"], "zscore_last_return": f["zscore_last_return"]}
        if min_momentum_30d is not None and row["momentum_30d"] < min_momentum_30d:
            continue
        if max_vol_pct is not None and row["vol20_annualised_pct"] > max_vol_pct:
            continue
        if rsi_min is not None and row["rsi14"] < rsi_min:
            continue
        if rsi_max is not None and row["rsi14"] > rsi_max:
            continue
        rows.append(row)
    rows.sort(key=lambda r: -(r["momentum_30d"] or 0))
    return {"filters": {"min_momentum_30d": min_momentum_30d, "max_vol_pct": max_vol_pct,
                        "rsi_min": rsi_min, "rsi_max": rsi_max},
            "count": len(rows), "results": rows[: max(1, min(int(limit), 100))],
            "price_source": "simulated", "note": "Deterministic feature screen across the registered simulated instruments."}
