"""External provider adapters: HTTP market data, signed exchange adapter (tested
against a local stub), and read-only Ethereum JSON-RPC balances.

Real network calls happen only when explicitly configured/allowed:
  * BinanceSpotAdapter / HttpMarketData accept `base_url` (defaults to the real
    public Binance endpoint). Tests point base_url at a loopback stub server.
  * Private signed calls require keys (keyvault or env FIN_BINANCE_API_KEY/SECRET).
  * All symbols are mapped to Binance pairs (BTC -> BTCUSDT, ...).
Nothing here executes a real order in tests or CI; live orders remain gated by
policy (live mode + admin approval).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import time
import urllib.parse
import urllib.request
from typing import Dict, List

from .store_audit import ApiError

BINANCE_BASE = "https://api.binance.com"
PAIR_SUFFIX = "USDT"


def _http_json(url: str, method: str = "GET", headers: Dict[str, str] | None = None,
               body: bytes | None = None, timeout: float = 8.0) -> dict:
    req = urllib.request.Request(url, data=body, method=method, headers={"User-Agent": "financial-system-build/provider", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            return json.loads(raw.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise ApiError(502, "provider_error", f"provider request failed: {str(exc)[:160]}") from exc


def _pair(symbol: str) -> str:
    s = symbol.upper()
    return s if s.endswith(PAIR_SUFFIX) else s + PAIR_SUFFIX


class BinancePublicMarketData:
    """Read-only public market data (ticker, depth, klines). No API key needed."""
    name = "binance_public"
    simulated = False

    def __init__(self, base_url: str | None = None):
        self.base = (base_url or BINANCE_BASE).rstrip("/")

    def get_ticker(self, symbol: str) -> dict:
        pair = _pair(symbol)
        d = _http_json(f"{self.base}/api/v3/ticker/price?symbol={pair}")
        try:
            price_minor = int(round(float(d["price"]) * 100))
        except Exception as exc:  # noqa: BLE001
            raise ApiError(502, "provider_error", "unexpected ticker payload") from exc
        return {"symbol": symbol.upper(), "pair": pair, "price_minor": price_minor, "source": self.name, "simulated": False}

    def get_candles(self, symbol: str, days: int = 30) -> List[dict]:
        pair = _pair(symbol)
        rows = _http_json(f"{self.base}/api/v3/klines?symbol={pair}&interval=1d&limit={max(2, min(days, 1000))}")
        out = []
        for r in rows:
            if not isinstance(r, list) or len(r) < 5:
                continue
            open_time = int(r[0]) // 1000
            out.append({"date": time.strftime("%Y-%m-%d", time.gmtime(open_time)), "price_minor": int(round(float(r[4]) * 100)), "simulated": False})
        return out

    def get_orderbook(self, symbol: str, depth: int = 10) -> dict:
        pair = _pair(symbol)
        d = _http_json(f"{self.base}/api/v3/depth?symbol={pair}&limit={max(1, min(depth, 100))}")
        bids = [{"price_minor": int(round(float(b[0]) * 100)), "qty": float(b[1])} for b in d.get("bids", [])]
        asks = [{"price_minor": int(round(float(a[0]) * 100)), "qty": float(a[1])} for a in d.get("asks", [])]
        return {"symbol": symbol.upper(), "pair": pair, "bids": bids, "asks": asks, "source": self.name, "simulated": False}


class BinanceSpotAdapter(BinancePublicMarketData):
    """Signed Binance spot adapter implementing the ExchangeAdapter contract.

    Tested against a local stub server in the test-suite. Requires API keys via
    the key vault (`binance`) or env FIN_BINANCE_API_KEY / FIN_BINANCE_API_SECRET.
    Live use is your responsibility and remains gated by policy in this system;
    keys must never have withdrawal permission.
    """
    name = "binance_spot"

    def __init__(self, conn=None, base_url: str | None = None):
        super().__init__(base_url)
        self.conn = conn

    def _keys(self):
        if self.conn is not None:
            from .keyvault import get_active_key
            try:
                raw = get_active_key(self.conn, "binance")
            except ApiError:
                raw = ""
        else:
            raw = ""
        if not raw:
            import os
            k = os.environ.get("FIN_BINANCE_API_KEY", "")
            s = os.environ.get("FIN_BINANCE_API_SECRET", "")
            raw = (k + "\n" + s) if k else ""
        if not raw:
            raise ApiError(404, "provider_key_missing", "no Binance API keys configured (vault 'binance' or FIN_BINANCE_API_KEY/SECRET)")
        parts = raw.split("\n")
        return parts[0], (parts[1] if len(parts) > 1 else "")

    def _signed(self, method: str, path: str, params: dict) -> dict:
        key, secret = self._keys()
        params = dict(params, timestamp=int(time.time() * 1000), recvWindow=5000)
        qs = urllib.parse.urlencode(params)
        sig = hmac.new(secret.encode(), qs.encode(), hashlib.sha256).hexdigest()
        url = f"{self.base}{path}?{qs}&signature={sig}"
        return _http_json(url, method=method, headers={"X-MBX-APIKEY": key})

    def get_balance(self) -> List[dict]:
        d = self._signed("GET", "/api/v3/account", {})
        return [{"asset": b["asset"], "free": b["free"], "locked": b["locked"]} for b in d.get("balances", []) if float(b.get("free", 0)) != 0]

    def get_positions(self) -> List[dict]:
        return []  # spot has no positions

    def place_order(self, order: dict) -> dict:
        params = {"symbol": _pair(order["symbol"]), "side": str(order["side"]).upper(), "type": "MARKET",
                  "quantity": order["qty"], "newClientOrderId": str(order.get("client_order_id", ""))[:36]}
        if order.get("order_type") == "limit":
            params["type"] = "LIMIT"
            params["price"] = str(order.get("limit_price_minor", 0) / 100.0)
            params["timeInForce"] = {"gtc": "GTC", "day": "GTC", "ioc": "IOC", "fok": "FOK"}.get(order.get("time_in_force", "gtc"), "GTC")
        return self._signed("POST", "/api/v3/order", params)

    def cancel_order(self, order_id: str) -> dict:
        raise ApiError(422, "invalid_request", "cancel requires symbol + originalClientOrderId in this thin adapter")

    def get_order(self, order_id: str) -> dict:
        return _http_json(f"{self.base}/api/v3/order?orderId={urllib.parse.quote(str(order_id))}")

    def get_open_orders(self) -> List[dict]:
        return self._signed("GET", "/api/v3/openOrders", {})

    def get_trade_history(self) -> List[dict]:
        return self._signed("GET", "/api/v3/myTrades", {"symbol": "BTCUSDT"})

    def get_markets(self) -> List[dict]:
        return [{"symbol": "BTC", "name": "Bitcoin", "asset_class": "crypto", "currency": "GBP", "engine": "Trading", "base_price_minor": 0}]


def market_provider(conn, kind: str | None = None):
    """Select the market data provider for this request (default: simulated)."""
    from .marketdata import SimulatedMarketData
    row = conn.execute("SELECT value FROM system_state WHERE key = 'market_provider'").fetchone()
    selected = kind or (row["value"] if row else "simulated") or "simulated"
    if selected == "simulated":
        return SimulatedMarketData(conn), "simulated"
    base_row = conn.execute("SELECT value FROM system_state WHERE key = 'provider_base_url'").fetchone()
    base = base_row["value"] if base_row and base_row["value"] else None
    if selected == "binance_public":
        return BinancePublicMarketData(base_url=base), "binance_public"
    raise ApiError(422, "invalid_provider", "market provider must be simulated or binance_public")


def select_provider(conn, session: dict, provider: str, base_url: str = "") -> dict:
    if not session or session.get("role") != "admin":
        raise ApiError(403, "admin_required", "only an administrator may change the market data provider")
    provider = str(provider or "").strip().lower()
    if provider not in ("simulated", "binance_public"):
        raise ApiError(422, "invalid_provider", "provider must be simulated or binance_public")
    from .store_audit import audit, iso_now
    conn.execute("INSERT INTO system_state(key, value) VALUES ('market_provider', ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (provider,))
    if base_url:
        if not (base_url.startswith("http://") or base_url.startswith("https://")):
            raise ApiError(422, "invalid_base_url", "base_url must be http(s)")
        conn.execute("INSERT INTO system_state(key, value) VALUES ('provider_base_url', ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (base_url.rstrip("/"),))
    audit(conn, session["email"], "market.provider_changed", {"provider": provider})
    return {"provider": provider, "base_url": base_url or "default", "changed_at": iso_now()}


# ------------------------------------------------------------- DeFi (read-only)
def _rpc(url: str, method: str, params: list) -> dict:
    data = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    return _http_json(url, method="POST", headers={"Content-Type": "application/json"}, body=data)


def eth_balance(address: str, rpc_url: str | None = None, token_contract: str | None = None,
                token_decimals: int = 18) -> dict:
    """Read-only Ethereum balance via JSON-RPC (eth_getBalance or ERC-20 balanceOf)."""
    import os
    url = rpc_url or os.environ.get("FIN_ETH_RPC_URL")
    if not url:
        raise ApiError(503, "rpc_not_configured", "pass rpc_url or set FIN_ETH_RPC_URL (read-only JSON-RPC endpoint)")
    if not (address.startswith("0x") and len(address) == 42 and all(c in "0123456789abcdefABCDEF" for c in address[2:])):
        raise ApiError(422, "invalid_address", "address must be a 0x-prefixed 20-byte hex address")
    if token_contract:
        if not token_contract.startswith("0x") or len(token_contract) != 42:
            raise ApiError(422, "invalid_token_contract", "token_contract must be a 0x-prefixed address")
        data = "0x70a08231" + "0" * 24 + address[2:].lower()
        res = _rpc(url, "eth_call", [{"to": token_contract, "data": data}, "latest"])
        if "error" in res:
            raise ApiError(502, "rpc_error", str(res["error"])[:160])
        raw = int(res.get("result", "0x0"), 16)
        val = raw / (10 ** token_decimals)
        return {"address": address, "token_contract": token_contract, "raw_wei": str(raw),
                "balance": val, "decimals": token_decimals, "rpc_method": "eth_call balanceOf", "read_only": True}
    res = _rpc(url, "eth_getBalance", [address, "latest"])
    if "error" in res:
        raise ApiError(502, "rpc_error", str(res["error"])[:160])
    raw = int(res.get("result", "0x0"), 16)
    return {"address": address, "raw_wei": str(raw), "balance_eth": raw / 1e18,
            "rpc_method": "eth_getBalance", "read_only": True}
