"""Provider-neutral execution adapter contract (handoff requirement 8).

A real exchange/broker integration must implement every ExchangeAdapter method.
No real provider is connected in this build: the live path uses
NullExchangeAdapter, which refuses all live actions with an explicit error.
SimulatedExchangeAdapter is an offline, deterministic implementation used for
contract tests and sandbox experiments — it is NOT a live venue and is always
labelled simulated.
"""

from __future__ import annotations

import itertools
import threading
from typing import Dict, List

from .store_audit import ApiError


class ExchangeAdapter:
    name = "abstract"
    simulated = False

    def get_markets(self) -> List[dict]:
        raise NotImplementedError

    def get_ticker(self, symbol: str) -> dict:
        raise NotImplementedError

    def get_orderbook(self, symbol: str, depth: int = 10) -> dict:
        raise NotImplementedError

    def get_candles(self, symbol: str, days: int = 30) -> List[dict]:
        raise NotImplementedError

    def get_balance(self) -> List[dict]:
        raise NotImplementedError

    def get_positions(self) -> List[dict]:
        raise NotImplementedError

    def place_order(self, order: dict) -> dict:
        raise NotImplementedError

    def cancel_order(self, order_id: str) -> dict:
        raise NotImplementedError

    def get_order(self, order_id: str) -> dict:
        raise NotImplementedError

    def get_open_orders(self) -> List[dict]:
        raise NotImplementedError

    def get_trade_history(self) -> List[dict]:
        raise NotImplementedError


class NullExchangeAdapter(ExchangeAdapter):
    """Honest placeholder: no real exchange is connected, so every live action
    is refused with `live_not_connected`. Live trading is NOT implemented."""

    name = "not-connected"

    def _refuse(self, *_args, **_kwargs):
        raise ApiError(501, "live_not_connected",
                       "no live exchange adapter is connected; live trading is disabled in this build")

    get_markets = _refuse
    get_ticker = _refuse
    get_orderbook = _refuse
    get_candles = _refuse
    get_balance = _refuse
    get_positions = _refuse
    place_order = _refuse
    cancel_order = _refuse
    get_order = _refuse
    get_open_orders = _refuse
    get_trade_history = _refuse


class SimulatedExchangeAdapter(ExchangeAdapter):
    """Deterministic in-memory venue used for adapter contract tests and offline
    sandbox play. Never connected to real funds; every response is marked
    simulated."""

    name = "simulated-sandbox"
    simulated = True

    def __init__(self, market):
        self.market = market  # SimulatedMarketData
        self._orders: Dict[str, dict] = {}
        self._seq = itertools.count(1)
        self._lock = threading.RLock()

    def get_markets(self):
        return self.market.get_markets()

    def get_ticker(self, symbol):
        t = dict(self.market.get_ticker(symbol))
        t["adapter"] = self.name
        return t

    def get_orderbook(self, symbol, depth: int = 10):
        price = self.market.get_ticker(symbol)["price_minor"]
        step = max(1, price // 1000)
        bids = [{"price_minor": max(1, price - step * (i + 1)), "qty": round(0.1 * (i + 1), 6)} for i in range(min(depth, 10))]
        asks = [{"price_minor": price + step * (i + 1), "qty": round(0.1 * (i + 1), 6)} for i in range(min(depth, 10))]
        return {"symbol": symbol.upper(), "bids": bids, "asks": asks, "simulated": True, "adapter": self.name}

    def get_candles(self, symbol, days: int = 30):
        return self.market.get_candles(symbol, days)

    def get_balance(self):
        return [{"currency": "GBP", "available_minor": 0, "simulated": True, "note": "sandbox balance is not funded"}]

    def get_positions(self):
        return []

    def place_order(self, order: dict) -> dict:
        symbol = str(order.get("symbol", "")).upper()
        side = str(order.get("side", "")).lower()
        try:
            qty = float(order.get("qty", 0))
        except (TypeError, ValueError):
            qty = 0.0
        if side not in ("buy", "sell") or qty <= 0:
            raise ApiError(422, "invalid_order", "side must be buy/sell and qty must be positive")
        price = self.market.get_ticker(symbol)["price_minor"]
        with self._lock:
            oid = f"SIM-{next(self._seq):06d}"
            rec = {"id": oid, "symbol": symbol, "side": side, "qty": qty, "status": "filled",
                   "fill_price_minor": price, "simulated": True, "adapter": self.name}
            self._orders[oid] = rec
            return dict(rec)

    def cancel_order(self, order_id: str) -> dict:
        with self._lock:
            rec = self._orders.get(str(order_id))
            if not rec:
                raise ApiError(404, "order_not_found", f"sandbox order {order_id} does not exist")
            if rec["status"] == "filled":
                raise ApiError(409, "already_filled", "a filled sandbox order cannot be cancelled")
            rec["status"] = "cancelled"
            return dict(rec)

    def get_order(self, order_id: str) -> dict:
        rec = self._orders.get(str(order_id))
        if not rec:
            raise ApiError(404, "order_not_found", f"sandbox order {order_id} does not exist")
        return dict(rec)

    def get_open_orders(self):
        return [dict(o) for o in self._orders.values() if o["status"] in ("open", "accepted")]

    def get_trade_history(self):
        return [dict(o) for o in self._orders.values() if o["status"] == "filled"]
