"""Financial reports derived from ledger balances."""

from __future__ import annotations

from .ledger import LedgerService
from .store_audit import iso_now


def balance_sheet(conn) -> dict:
    ledger = LedgerService(conn)
    rows = ledger.balances()
    by_type = {}
    for r in rows:
        t = by_type.setdefault(r["type"], {})
        t[r["currency"]] = t.get(r["currency"], 0) + r["balance_minor"]
    assets = by_type.get("asset", {})
    liabilities = by_type.get("liability", {})
    equity = by_type.get("equity", {})
    income = by_type.get("income", {})
    expense = by_type.get("expense", {})
    currencies = sorted(set(assets) | set(liabilities) | set(equity) | set(income) | set(expense))
    per_currency = []
    for c in currencies:
        a = assets.get(c, 0)
        li = liabilities.get(c, 0)
        eq = equity.get(c, 0)
        inc = income.get(c, 0)
        exp = expense.get(c, 0)
        # accounting equation with unclosed earnings: assets = liabilities + equity + (income - expense)
        rhs = li + eq + inc - exp
        per_currency.append({"currency": c, "assets_minor": a, "liabilities_minor": li,
                             "equity_minor": eq, "income_minor": inc, "expense_minor": exp,
                             "retained_earnings_minor": inc - exp, "liabilities_plus_equity_minor": rhs,
                             "difference_minor": a - rhs, "balanced": a == rhs})
    return {"generated_at": iso_now(), "currencies": per_currency,
            "balanced": all(c["balanced"] for c in per_currency),
            "basis": "ledger balances only; no fair-value marks or accruals applied"}


def performance_from_snapshots(conn) -> dict:
    """Performance derived from equity snapshots. TWR assumes no external cash
    flows between snapshots; annualisation uses the mean snapshot interval."""
    import math
    from .portfolio import PortfolioService
    snaps = PortfolioService(conn).list_snapshots(1000)
    n = len(snaps)
    if n < 2:
        return {"snapshots": n, "available": False,
                "note": "record at least two equity snapshots (fills and manual snapshots create them) to compute a curve",
                "method": "time-weighted returns between consecutive equity snapshots"}
    eq = [float(s["equity_minor"]) for s in snaps]
    rets = []
    days = []
    import datetime as _dt
    def _parse(ts):
        return _dt.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ")
    for i in range(1, n):
        if eq[i - 1] > 0:
            rets.append(eq[i] / eq[i - 1] - 1.0)
        d = (_parse(snaps[i]["ts"]) - _parse(snaps[i - 1]["ts"])).total_seconds() / 86400.0
        days.append(max(d, 1.0 / 1440.0))
    twr = 1.0
    for r in rets:
        twr *= (1.0 + r)
    total_ret = (twr - 1.0) * 100.0
    mean_d = sum(days) / len(days) if days else 1.0
    years = sum(days) / 365.0
    # CAGR needs at least one day of history to avoid an unrepresentative annualisation
    cagr = ((twr) ** (1.0 / years) - 1.0) * 100.0 if years >= 1.0 / 365.0 and twr > 0 else None
    mean_r = sum(rets) / len(rets) if rets else 0.0
    var = sum((r - mean_r) ** 2 for r in rets) / (len(rets) - 1) if len(rets) > 1 else 0.0
    sd = math.sqrt(max(var, 0.0))
    periods_per_year = 365.0 / mean_d
    vol = sd * math.sqrt(periods_per_year) * 100.0 if sd > 0 else 0.0
    sharpe = (mean_r / sd * math.sqrt(periods_per_year)) if sd > 0 else 0.0
    peak = eq[0]
    max_dd = 0.0
    for v in eq:
        peak = max(peak, v)
        if peak > 0:
            max_dd = max(max_dd, (peak - v) / peak * 100.0)
    return {
        "available": True, "snapshots": n, "start": snaps[0]["ts"], "end": snaps[-1]["ts"],
        "first_equity_minor": int(eq[0]), "last_equity_minor": int(eq[-1]),
        "total_return_pct": round(total_ret, 3), "cagr_pct": (round(cagr, 3) if cagr is not None else None),
        "annualised_vol_pct": round(vol, 3), "sharpe": round(sharpe, 3),
        "max_drawdown_pct": round(max_dd, 3),
        "mean_interval_days": round(mean_d, 4),
        "series": [{"ts": s["ts"], "equity_minor": s["equity_minor"], "source": s["source"]} for s in snaps],
        "method": "time-weighted return between equity snapshots (external cash flows between snapshots are not separated); CAGR is null when history spans less than one day",
        "simulated_valuation": True,
    }
