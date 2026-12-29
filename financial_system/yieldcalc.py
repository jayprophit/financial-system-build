"""Yield / compound-interest projections and simulated DCA backtests.

All outputs are SIMULATED estimates. They are not guarantees and not advice.
"""

from __future__ import annotations

from .marketdata import SimulatedMarketData
from .store_audit import ApiError

PERIODS_PER_YEAR = {"annual": 1, "semi_annual": 2, "quarterly": 4, "monthly": 12, "daily": 365}


def compound_projection(principal_minor: int, annual_rate_pct: float, years: float,
                        compounding: str = "monthly", monthly_contribution_minor: int = 0,
                        fee_bps: int = 0, inflation_pct: float = 0.0) -> dict:
    if isinstance(principal_minor, bool) or not isinstance(principal_minor, int) or principal_minor < 0:
        raise ApiError(422, "invalid_principal", "principal_minor must be a non-negative integer")
    if not (0 <= annual_rate_pct <= 100):
        raise ApiError(422, "invalid_rate", "annual_rate_pct must be between 0 and 100")
    if not (0 < years <= 60):
        raise ApiError(422, "invalid_years", "years must be between 0 and 60")
    if compounding not in PERIODS_PER_YEAR:
        raise ApiError(422, "invalid_compounding", "compounding must be one of " + ", ".join(PERIODS_PER_YEAR))
    if isinstance(monthly_contribution_minor, bool) or not isinstance(monthly_contribution_minor, int) or monthly_contribution_minor < 0:
        raise ApiError(422, "invalid_contribution", "monthly_contribution_minor must be a non-negative integer")

    n = PERIODS_PER_YEAR[compounding]
    net_annual = max(0.0, annual_rate_pct) / 100.0 - max(0, int(fee_bps)) / 10000.0
    rate_per_period = net_annual / n
    months = int(round(years * 12))
    balance = float(principal_minor)
    schedule = []
    total_contrib = 0
    if n > 12:
        monthly_rate = (1.0 + rate_per_period) ** (n / 12.0) - 1.0
        for month in range(1, months + 1):
            balance = balance * (1.0 + monthly_rate) + monthly_contribution_minor
            total_contrib += monthly_contribution_minor
            if month % 12 == 0:
                schedule.append({"year": month // 12, "balance_minor": int(round(balance))})
    else:
        months_per_period = int(12 / n)
        for month in range(1, months + 1):
            balance += monthly_contribution_minor
            total_contrib += monthly_contribution_minor
            if month % months_per_period == 0:
                balance *= (1.0 + rate_per_period)
            if month % 12 == 0:
                schedule.append({"year": month // 12, "balance_minor": int(round(balance))})
    final = int(round(balance))
    real_final = int(round(final / ((1.0 + max(0.0, inflation_pct) / 100.0) ** years)))
    return {
        "input": {"principal_minor": principal_minor, "annual_rate_pct": annual_rate_pct, "years": years,
                  "compounding": compounding, "monthly_contribution_minor": monthly_contribution_minor,
                  "fee_bps": int(fee_bps), "inflation_pct": inflation_pct},
        "future_value_minor": final,
        "total_contributions_minor": principal_minor + total_contrib,
        "total_growth_minor": final - (principal_minor + total_contrib),
        "inflation_adjusted_minor": real_final,
        "schedule_yearly": schedule,
        "simulated": True,
        "guaranteed": False,
        "note": "Estimate only. Not a guarantee, forecast or financial advice.",
    }


def dca_backtest(conn, symbol: str, daily_minor: int, days: int = 90, fee_bps: int = 10) -> dict:
    if isinstance(daily_minor, bool) or not isinstance(daily_minor, int) or daily_minor <= 0:
        raise ApiError(422, "invalid_amount", "daily_minor must be a positive integer")
    if not (2 <= days <= 3650):
        raise ApiError(422, "invalid_days", "days must be between 2 and 3650")
    market = SimulatedMarketData(conn)
    candles = market.get_candles(symbol, days)
    units = 0.0
    invested = 0
    fees = 0
    peak_value = 0
    max_dd = 0.0
    for c in candles:
        price = c["price_minor"]
        fee = max(0, int(round(daily_minor * fee_bps / 10000)))
        spend = daily_minor - fee
        if fee >= daily_minor:
            continue
        units += spend / price
        invested += daily_minor
        fees += fee
        value = int(round(units * price))
        peak_value = max(peak_value, value)
        if peak_value > 0:
            max_dd = max(max_dd, (peak_value - value) / peak_value * 100.0)
    final_value = int(round(units * candles[-1]["price_minor"]))
    total_return_pct = round((final_value - invested) / invested * 100.0, 2) if invested else 0.0
    return {
        "strategy": "DCA", "symbol": symbol, "days": days, "daily_minor": daily_minor,
        "units": round(units, 8), "invested_minor": invested, "fees_minor": fees,
        "final_value_minor": final_value, "total_return_pct": total_return_pct,
        "max_drawdown_pct": round(max_dd, 2),
        "simulated": True, "price_source": "simulated",
        "note": "Backtest on simulated prices with simulated fees. Past or simulated performance does not predict future results.",
    }
