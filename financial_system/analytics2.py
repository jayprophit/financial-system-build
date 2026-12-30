"""Blocker-removal analytics: portfolio optimisers, yield curve bootstrap, option
chain + American binomial, Monte-Carlo FIRE, sentiment, anomaly scoring, PDF
tear sheet and Prometheus metrics text.

Deterministic, stdlib only, simulated data.
"""
from __future__ import annotations

import math
import random
from typing import Dict, List

from .analytics import DEFAULT_SCENARIOS, black_scholes
from .marketdata import SimulatedMarketData
from .store_audit import ApiError


# ------------------------------------------------------------------ optimisers
def _stats(conn, days: int = 120):
    market = SimulatedMarketData(conn)
    syms = [r["symbol"] for r in conn.execute(
        "SELECT symbol FROM instruments WHERE enabled = 1 AND asset_class IN ('crypto','etf','bond') AND currency = 'GBP' ORDER BY symbol")]
    rets = {}
    for s in syms:
        cs = market.get_candles(s, days)
        closes = [float(c["price_minor"]) for c in cs]
        rets[s] = [(closes[i] / closes[i - 1] - 1.0) for i in range(1, len(closes))]
    n = min(len(v) for v in rets.values()) if rets else 0
    rets = {s: v[-n:] for s, v in rets.items()}
    mean = {s: (sum(v) / n if n else 0.0) * 365.0 for s, v in rets.items()}
    def cov(a, b):
        if n < 2:
            return 0.0
        ma = sum(rets[a]) / n; mb = sum(rets[b]) / n
        return sum((rets[a][i] - ma) * (rets[b][i] - mb) for i in range(n)) / (n - 1) * 365.0
    mat = {a: {b: cov(a, b) for b in syms} for a in syms}
    return syms, mean, mat, n


def _project_caps(conn, syms, w):
    caps = {}
    cap_row = conn.execute("SELECT value_minor FROM risk_limits WHERE scope='global' AND key='max_asset_class_pct'").fetchone()
    cap = (float(cap_row["value_minor"]) / 100.0) if cap_row and cap_row["value_minor"] else 1.0
    ac = {r["symbol"]: r["asset_class"] for r in conn.execute("SELECT symbol, asset_class FROM instruments")}
    for _ in range(30):
        for s in syms:
            w[s] = max(0.0, w[s])
        tot = sum(w.values()) or 1.0
        w = {s: v / tot for s, v in w.items()}
        class_w = {}
        for s in syms:
            class_w[ac.get(s, "x")] = class_w.get(ac.get(s, "x"), 0.0) + w[s]
        changed = False
        for s in syms:
            if class_w.get(ac.get(s, "x"), 0) > cap + 1e-9 and w[s] > 0:
                w[s] *= 0.95; changed = True
        if not changed:
            break
    tot = sum(w.values()) or 1.0
    return {s: round(v / tot, 6) for s, v in w.items()}


def optimize_portfolio(conn, method: str = "inverse_vol", days: int = 120) -> dict:
    method = str(method or "").strip().lower()
    if method not in ("inverse_vol", "min_variance", "max_sharpe", "hrp"):
        raise ApiError(422, "invalid_method", "method must be inverse_vol, min_variance, max_sharpe or hrp")
    syms, mean, cov, n = _stats(conn, days)
    if not syms:
        return {"method": method, "weights": [], "note": "no enabled instruments"}
    if method == "inverse_vol":
        w = {s: 1.0 / math.sqrt(max(cov[s][s], 1e-12)) for s in syms}
        w = _project_caps(conn, syms, w)
        explanation = "inverse volatility (1/sigma), capped"
    elif method == "min_variance":
        # projected gradient descent on w^T Cov w with long-only simplex + caps
        w = {s: 1.0 / len(syms) for s in syms}
        for step in range(300):
            lr = 0.2 / (1 + step / 40.0)
            grad = {a: sum(cov[a][b] * w[b] for b in syms) for a in syms}
            scale = max(1e-12, sum(abs(v) for v in grad.values()))
            for s in syms:
                w[s] -= lr * grad[s] / scale
            w = _project_caps(conn, syms, w)
        explanation = "projected gradient descent minimising w^T Cov w, long-only, capped"
    elif method == "max_sharpe":
        w = {s: 1.0 / len(syms) for s in syms}
        rf = 0.04
        for step in range(300):
            lr = 0.3 / (1 + step / 40.0)
            port = sum(w[s] * mean[s] for s in syms)
            var = sum(w[a] * cov[a][b] * w[b] for a in syms for b in syms)
            sd = math.sqrt(max(var, 1e-12))
            excess = port - rf
            grad = {}
            for s in syms:
                dvar = 2 * sum(cov[s][b] * w[b] for b in syms)
                dsharpe = mean[s] / sd - excess * dvar / (2 * sd ** 3)
                grad[s] = dsharpe
            scale = max(1e-12, sum(abs(v) for v in grad.values()))
            for s in syms:
                w[s] += lr * grad[s] / scale
            w = _project_caps(conn, syms, w)
        explanation = "projected gradient ascent on annualised Sharpe (rf 4%) with simulated historical mean/cov"
    else:  # hrp
        corr = {}
        for a in syms:
            corr[a] = {}
            for b in syms:
                denom = math.sqrt(max(cov[a][a] * cov[b][b], 1e-18))
                corr[a][b] = cov[a][b] / denom if denom else 0.0
        clusters = [[s] for s in syms]
        while len(clusters) > 1:
            best = None
            for i in range(len(clusters)):
                for j in range(i + 1, len(clusters)):
                    d = 1 - min(corr[a][b] for a in clusters[i] for b in clusters[j])
                    if best is None or d < best[0]:
                        best = (d, i, j)
            _, i, j = best
            clusters[i] = clusters[i] + clusters[j]
            clusters.pop(j)
        order = clusters[0]
        var = {s: cov[s][s] for s in syms}
        w = {s: 0.0 for s in syms}
        groups = [[s] for s in order]
        def split(gs):
            if len(gs) <= 1:
                return {gs[0]: 1.0} if gs else {}
            mid = len(gs) // 2
            left, right = gs[:mid], gs[mid:]
            vl = sum(var[s] for s in left); vr = sum(var[s] for s in right)
            al = (1.0 / vl) / ((1.0 / vl) + (1.0 / vr)) if vl > 0 and vr > 0 else 0.5
            out = {}
            for k, v in split(left).items():
                out[k] = v * al
            for k, v in split(right).items():
                out[k] = v * (1 - al)
            return out
        w = split(order)
        w = _project_caps(conn, syms, w)
        explanation = "hierarchical risk parity (single-linkage clustering on correlation + recursive bisection by variance)"
    port_mean = sum(w[s] * mean[s] for s in syms)
    port_var = sum(w[a] * cov[a][b] * w[b] for a in syms for b in syms)
    return {
        "method": method, "explanation": explanation, "lookback_days": n,
        "weights": [{"symbol": s, "weight_pct": round(w[s] * 100.0, 2), "asset_class": conn.execute("SELECT asset_class FROM instruments WHERE symbol=?", (s,)).fetchone()["asset_class"]} for s in syms],
        "expected_annual_return_pct": round(port_mean * 100.0, 3),
        "annualised_vol_pct": round(math.sqrt(max(port_var, 0.0)) * 100.0, 3),
        "sharpe_at_rf4": round((port_mean - 0.04) / math.sqrt(max(port_var, 1e-12)), 3),
        "orders_placed": 0, "price_source": "simulated",
        "note": "Allocation proposal only on simulated history - not advice, not an order.",
    }


# ---------------------------------------------------------------- yield curve
def yield_curve(instruments: List[dict], max_years: float = 30.0) -> dict:
    """Bootstrap zero rates from cash deposits and par bonds (annual compounding)."""
    if not isinstance(instruments, list) or not instruments:
        raise ApiError(422, "invalid_instruments", "provide instruments: [{type:'deposit'|'par', years, rate_pct}...]")
    pts = []
    for i, ins in enumerate(instruments):
        if not isinstance(ins, dict):
            raise ApiError(422, "invalid_instruments", f"instrument {i} must be an object")
        t = ins.get("type", "deposit")
        if t not in ("deposit", "par"):
            raise ApiError(422, "invalid_instruments", f"instrument {i}: type must be deposit or par")
        y = ins.get("years"); r = ins.get("rate_pct")
        if not isinstance(y, (int, float)) or y <= 0 or not isinstance(r, (int, float)):
            raise ApiError(422, "invalid_instruments", f"instrument {i}: years>0 and rate_pct required")
        pts.append((float(y), float(r) / 100.0, t))
    pts.sort()
    zeros: List[tuple] = []  # (years, zero rate decimal)
    for years, rate, t in pts:
        if t == "deposit" or not zeros:
            zeros.append((years, rate))
            continue
        # par bond: coupon = rate; par=1 => 1 = sum(c/(1+z_i)^i) + (1+c)/(1+z_n)^n
        n = int(round(years))
        # use annual coupons; interpolate zeros for intermediate years
        def interp(t_y):
            for i in range(1, len(zeros)):
                if zeros[i][0] >= t_y:
                    x0, y0 = zeros[i - 1]; x1, y1 = zeros[i]
                    return y0 + (y1 - y0) * ((t_y - x0) / (x1 - x0) if x1 > x0 else 0)
            return zeros[-1][1] if zeros else rate
        c = rate
        pv_coupons = 0.0
        for k in range(1, n):
            z = interp(k)
            pv_coupons += c / ((1 + z) ** k)
        last = (1 + c) / max(1e-9, 1 - pv_coupons)
        zero_n = last ** (1.0 / n) - 1.0 if last > 0 else rate
        zeros.append((years, zero_n))
    zeros.sort()
    curve = [{"years": round(y, 4), "zero_rate_pct": round(z * 100.0, 4),
              "discount_factor": round(1.0 / ((1 + z) ** y), 6)} for y, z in zeros]

    def df(t_y):
        if t_y <= zeros[0][0]:
            z = zeros[0][1]
            return 1.0 / ((1 + z) ** t_y)
        for i in range(1, len(zeros)):
            if t_y <= zeros[i][0]:
                x0, y0 = zeros[i - 1]; x1, y1 = zeros[i]
                z = y0 + (y1 - y0) * ((t_y - x0) / (x1 - x0) if x1 > x0 else 0)
                return 1.0 / ((1 + z) ** t_y)
        z = zeros[-1][1]
        return 1.0 / ((1 + z) ** t_y)
    return {"zero_curve": curve, "discount_function": "linear interpolation on zero rates, annual compounding",
            "method": "deposit zeros + par-bond bootstrap", "note": "Indicative curve built from supplied inputs."}


def price_bond_from_curve(face: float, coupon_rate_pct: float, years: float, curve: dict, freq: int = 1) -> dict:
    zeros = [(c["years"], c["zero_rate_pct"] / 100.0) for c in curve["zero_curve"]]

    def df(t_y):
        if t_y <= zeros[0][0]:
            return 1.0 / ((1 + zeros[0][1]) ** t_y)
        for i in range(1, len(zeros)):
            if t_y <= zeros[i][0]:
                x0, y0 = zeros[i - 1]; x1, y1 = zeros[i]
                z = y0 + (y1 - y0) * ((t_y - x0) / (x1 - x0) if x1 > x0 else 0)
                return 1.0 / ((1 + z) ** t_y)
        return 1.0 / ((1 + zeros[-1][1]) ** t_y)
    n = max(1, int(round(years * freq)))
    c = face * coupon_rate_pct / 100.0 / freq
    pv = 0.0
    for k in range(1, n + 1):
        t = k / freq
        pv += (c + (face if k == n else 0.0)) * df(t)
    return {"price": round(pv, 4), "face": face, "coupon_rate_pct": coupon_rate_pct,
            "years": years, "frequency": freq, "method": "sum of cash flows discounted off bootstrapped zero curve"}


# --------------------------------------------------- option chain + American
def binomial_american(spot: float, strike: float, t_years: float, rate: float, vol: float,
                      option_type: str = "call", steps: int = 100) -> dict:
    if option_type not in ("call", "put"):
        raise ApiError(422, "invalid_option_type", "option_type must be call or put")
    steps = max(10, min(int(steps), 800))
    dt = t_years / steps
    u = math.exp(vol * math.sqrt(dt))
    d = 1.0 / u
    p = (math.exp(rate * dt) - d) / (u - d)
    disc = math.exp(-rate * dt)
    vals = []
    for i in range(steps + 1):
        s = spot * (u ** i) * (d ** (steps - i))
        intrinsic = max(s - strike, 0.0) if option_type == "call" else max(strike - s, 0.0)
        vals.append(intrinsic)
    for step in range(steps - 1, -1, -1):
        new = []
        for i in range(step + 1):
            hold = disc * (p * vals[i + 1] + (1 - p) * vals[i])
            s = spot * (u ** i) * (d ** (step - i))
            intrinsic = max(s - strike, 0.0) if option_type == "call" else max(strike - s, 0.0)
            new.append(max(hold, intrinsic))
        vals = new
    return {"price": round(vals[0], 6), "steps": steps, "option_type": option_type,
            "method": "Cox-Ross-Rubinstein binomial American option"}


def option_chain(spot: float, t_years: float, rate_pct: float, vol_pct: float, strikes: List[float] | None = None,
                 count: int = 5) -> dict:
    rate = rate_pct / 100.0; vol = vol_pct / 100.0
    if strikes is None:
        step = max(0.01, round(spot * 0.05, 2))
        k = max(1, min(int(count), 15))
        strikes = [round(spot + step * i, 2) for i in range(-k, k + 1)]
    rows = []
    for k in sorted(strikes):
        if k <= 0:
            continue
        c = black_scholes(spot, k, t_years, rate, vol, "call")
        p = black_scholes(spot, k, t_years, rate, vol, "put")
        am_c = binomial_american(spot, k, t_years, rate, vol, "call")
        am_p = binomial_american(spot, k, t_years, rate, vol, "put")
        rows.append({"strike": k, "call": round(c["price"], 4), "put": round(p["price"], 4),
                     "call_delta": round(c["delta"], 4), "put_delta": round(p["delta"], 4),
                     "call_american": am_c["price"], "put_american": am_p["price"]})
    return {"spot": spot, "t_years": t_years, "rate_pct": rate_pct, "vol_pct": vol_pct,
            "chain": rows, "note": "European Black-Scholes plus American binomial (100 steps) on indicative inputs."}


# ------------------------------------------------------------- FIRE Monte Carlo
def fire_monte_carlo(current_minor: int, monthly_contribution_minor: int, annual_spend_minor: int,
                     annual_return_pct: float = 5.0, annual_vol_pct: float = 15.0, withdrawal_rate_pct: float = 4.0,
                     years: int = 30, runs: int = 500, seed: int = 42) -> dict:
    for name, val, lo in (("current_minor", current_minor, 0), ("monthly_contribution_minor", monthly_contribution_minor, 0),
                          ("annual_spend_minor", annual_spend_minor, 0)):
        if isinstance(val, bool) or not isinstance(val, int) or val < lo:
            raise ApiError(422, "invalid_" + name, f"{name} must be a non-negative integer")
    if annual_spend_minor <= 0 or withdrawal_rate_pct <= 0:
        return {"available": False, "note": "annual_spend and withdrawal rate must be positive"}
    if not (1 <= years <= 60) or not (50 <= runs <= 20000):
        raise ApiError(422, "invalid_range", "years 1-60, runs 50-20000")
    target = annual_spend_minor / (withdrawal_rate_pct / 100.0)
    mu_m = (1 + annual_return_pct / 100.0) ** (1 / 12.0) - 1.0
    sigma_m = (annual_vol_pct / 100.0) / math.sqrt(12.0)
    rng = random.Random(seed)
    finals, reach_months = [], []
    for _ in range(runs):
        bal = float(current_minor)
        hit = None
        for m in range(1, years * 12 + 1):
            r = rng.gauss(mu_m, sigma_m)
            bal = bal * (1.0 + r) + monthly_contribution_minor
            if hit is None and bal >= target:
                hit = m
                break
        finals.append(bal)
        reach_months.append(hit)
    finals.sort()
    reached = [m for m in reach_months if m is not None]
    def pct(p):
        idx = max(0, min(len(finals) - 1, int(p * (len(finals) - 1))))
        return round(finals[idx], 2)
    return {"fi_number_minor": round(target, 2), "runs": runs, "years": years, "seed": seed,
            "annual_return_pct": annual_return_pct, "annual_vol_pct": annual_vol_pct,
            "probability_reached_within_years_pct": round(100.0 * len(reached) / runs, 2),
            "median_months_to_fi": round(sorted(reached)[len(reached) // 2], 1) if reached else None,
            "final_balance_percentiles_minor": {"p10": pct(0.10), "p50": pct(0.50), "p90": pct(0.90)},
            "method": "Monte-Carlo monthly returns ~ Normal(mu, sigma), deterministic seed, no fees/tax",
            "simulated": True, "guaranteed": False,
            "note": "Stochastic projection; results vary with seed and assumptions. Not advice."}


# ------------------------------------------------------- sentiment + anomaly
_POS = {"surge", "beat", "beats", "growth", "profit", "profits", "gain", "gains", "rally", "upgrade", "record", "strong", "bullish", "rise", "rises", "jump", "soar", "soars", "win", "outperform", "positive", "approval", "adoption"}
_NEG = {"plunge", "miss", "misses", "loss", "losses", "crash", "downgrade", "weak", "bearish", "fall", "falls", "drop", "drops", "lawsuit", "fraud", "hack", "breach", "bankrupt", "bankruptcy", "negative", "cut", "cuts", "warning", "delay", "probe", "fine"}
_NEGATORS = {"not", "no", "never", "without"}


def sentiment(texts: List[str]) -> dict:
    if not isinstance(texts, list) or not texts or len(texts) > 200:
        raise ApiError(422, "invalid_texts", "provide 1-200 texts")
    out = []
    total = 0
    for t in texts:
        words = [w.strip(".,!?;:\"'()[]").lower() for w in str(t).split() if w.strip()]
        score = 0
        for i, w in enumerate(words):
            val = 1 if w in _POS else (-1 if w in _NEG else 0)
            if val and i > 0 and words[i - 1] in _NEGATORS:
                val = -val
            score += val
        label = "positive" if score > 0 else ("negative" if score < 0 else "neutral")
        out.append({"text": str(t)[:200], "score": score, "label": label})
        total += score
    avg = total / len(texts)
    return {"results": out, "average_score": round(avg, 3),
            "overall": "positive" if avg > 0.1 else ("negative" if avg < -0.1 else "neutral"),
            "method": "deterministic lexicon + negation window; NOT a trained model and not advice",
            "simulated": False}


def anomaly_score(conn, amount_minor: int, symbol: str | None = None) -> dict:
    if isinstance(amount_minor, bool) or not isinstance(amount_minor, int) or amount_minor <= 0:
        raise ApiError(422, "invalid_amount", "amount_minor must be a positive integer")
    amounts = [float(r["amount_minor"]) for r in conn.execute(
        "SELECT p.amount_minor FROM postings p JOIN journal_entries j ON j.id=p.entry_id WHERE j.status IN ('posted','reversed') AND p.direction='debit'")]
    flags = []
    score = 0.0
    if len(amounts) >= 5:
        mean = sum(amounts) / len(amounts)
        sd = math.sqrt(sum((a - mean) ** 2 for a in amounts) / (len(amounts) - 1)) or 1.0
        z = (amount_minor - mean) / sd
        score += max(0.0, min(abs(z) / 5.0, 1.0))
        if abs(z) > 3:
            flags.append(f"amount z-score {z:.2f} > 3 vs ledger debit history")
    else:
        z = None
    from .store_audit import iso_now
    day = iso_now()[:10]
    orders_today = conn.execute("SELECT COUNT(*) AS c FROM orders WHERE substr(created_at,1,10)=?", (day,)).fetchone()["c"]
    if orders_today >= 20:
        score += 0.3; flags.append(f"high order velocity today ({orders_today})")
    if symbol:
        pos = conn.execute("SELECT qty FROM positions WHERE symbol=?", (symbol,)).fetchone()
        if pos and pos["qty"] <= 0:
            flags.append("asset has no open position")
    score = round(min(score, 1.0), 3)
    return {"amount_minor": amount_minor, "symbol": symbol, "z_score": round(z, 3) if z is not None else None,
            "score": score, "risk_band": "high" if score >= 0.7 else ("medium" if score >= 0.35 else "low"),
            "flags": flags, "method": "deterministic z-score on ledger debit amounts + order velocity",
            "note": "Heuristic, explainable scoring; not a trained fraud model."}


def prometheus_text(metrics: dict) -> str:
    lines = ["# HELP financial_system_info Build info", "# TYPE financial_system_info gauge",
             f'financial_system_info{{version="{metrics.get("version", "")}"}} 1']
    for k, v in metrics.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            name = "financial_system_" + k
            lines.append(f"# TYPE {name} gauge")
            lines.append(f"{name} {v}")
    return "\n".join(lines) + "\n"
