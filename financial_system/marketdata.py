"""Provider-neutral market data adapter and deterministic simulation provider.

Base prices and FX rates in this module are SIMULATED reference values for
paper mode, backtests and tests. They are not live market facts and must be
revalidated against real providers before any live use.
"""

from __future__ import annotations

import datetime as _dt
import math
from typing import List, Optional

from .store_audit import ApiError


class MarketDataAdapter:
    name = "abstract"

    def get_markets(self) -> List[dict]:
        raise NotImplementedError

    def get_ticker(self, symbol: str) -> dict:
        raise NotImplementedError

    def get_candles(self, symbol: str, days: int = 30) -> List[dict]:
        raise NotImplementedError


class SimulatedMarketData(MarketDataAdapter):
    """Deterministic synthetic price provider: price(symbol, day) is a stable
    function of the instrument base price and the date, so tests and demos are
    reproducible."""

    name = "simulated"

    def __init__(self, conn):
        self.conn = conn

    def _instrument(self, symbol: str) -> dict:
        row = self.conn.execute("SELECT * FROM instruments WHERE symbol = ?", (str(symbol).upper(),)).fetchone()
        if not row:
            raise ApiError(404, "instrument_not_found", f"instrument '{symbol}' is not registered")
        return dict(row)

    def _price_for_day(self, inst: dict, day: _dt.date) -> int:
        # stable pseudo-random drift within +/- 8% of base price
        seed = abs(hash((inst["symbol"], day.toordinal()))) % 1000 if False else (
            int(day.strftime("%Y%m%d")) * 7919 + sum(ord(c) for c in inst["symbol"]) * 104729) % 1000
        drift = (seed / 1000.0 - 0.5) * 0.16
        return max(1, int(round(inst["base_price_minor"] * (1.0 + drift))))

    def get_markets(self) -> List[dict]:
        return [dict(r) for r in self.conn.execute("SELECT * FROM instruments ORDER BY symbol")]

    def get_ticker(self, symbol: str) -> dict:
        inst = self._instrument(symbol)
        today = _dt.datetime.now(_dt.timezone.utc).date()
        price = self._price_for_day(inst, today)
        return {
            "symbol": inst["symbol"], "name": inst["name"], "asset_class": inst["asset_class"],
            "currency": inst["currency"], "engine": inst["engine"],
            "price_minor": price, "source": self.name, "simulated": True,
        }

    def get_candles(self, symbol: str, days: int = 30) -> List[dict]:
        inst = self._instrument(symbol)
        today = _dt.datetime.now(_dt.timezone.utc).date()
        out = []
        for i in range(days - 1, -1, -1):
            day = today - _dt.timedelta(days=i)
            out.append({"date": day.isoformat(), "price_minor": self._price_for_day(inst, day), "simulated": True})
        return out

    def fx_rate(self, base: str, quote: str) -> float:
        base, quote = base.upper(), quote.upper()
        if base == quote:
            return 1.0
        row = self.conn.execute("SELECT rate FROM fx_rates WHERE base = ? AND quote = ?", (base, quote)).fetchone()
        if row:
            return float(row["rate"])
        inv = self.conn.execute("SELECT rate FROM fx_rates WHERE base = ? AND quote = ?", (quote, base)).fetchone()
        if inv and float(inv["rate"]) > 0:
            return 1.0 / float(inv["rate"])
        raise ApiError(404, "fx_rate_not_found", f"no stored FX rate for {base}/{quote}")

    def to_base(self, amount_minor: int, currency: str, base: str = "GBP") -> int:
        rate = self.fx_rate(currency, base)
        return int(round(amount_minor * rate))


class ExchangeAdapter:
    """Provider-neutral execution adapter interface (protocol for live brokers)."""

    name = "abstract"

    def place_order(self, order: dict) -> dict:
        raise NotImplementedError

    def cancel_order(self, order_id: str) -> dict:
        raise NotImplementedError


class NullExchangeAdapter(ExchangeAdapter):
    """Honest placeholder: no real exchange is connected, so live orders are
    refused with an explicit reason. Live trading is NOT implemented."""

    name = "not-connected"

    def place_order(self, order: dict) -> dict:
        raise ApiError(501, "live_not_connected", "no live exchange adapter is connected; live trading is disabled in this build")

    def cancel_order(self, order_id: str) -> dict:
        raise ApiError(501, "live_not_connected", "no live exchange adapter is connected")
