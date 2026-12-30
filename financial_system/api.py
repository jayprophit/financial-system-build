"""HTTP JSON API (v1) and static dashboard server for the Financial System Build.

Standard library only: http.server.ThreadingHTTPServer + sqlite3.
Every route is authenticated except /api/v1/health, /api/v1/auth/login and the
static dashboard shell. Roles: viewer < trader < admin.
"""

from __future__ import annotations

import json
import mimetypes
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlsplit

from . import __version__
from . import analytics as an
from .ai import models as ai_models
from .ai.service import AIIntelligenceService
from .alerts import (acknowledge_alert, create_rule, delete_rule, evaluate_rules, list_alerts,
                     list_rules)
from .auth import (authenticate, create_user, list_users, login, logout, mfa_activate,
                   mfa_disable, mfa_enroll, mfa_status, require, set_user_disabled, set_user_role)
from .db import connect, init_db
from .reconcile import ReconciliationService
from .reports import balance_sheet, performance_from_snapshots
from .strategy import StrategyService
from .ledger import LedgerService
from .marketdata import SimulatedMarketData
from .policy import PolicyEngine
from .portfolio import PortfolioService
from .risk import RiskEngine
from .service import SystemService
from .store_audit import ApiError, audit, iso_now, verify_audit_chain
from .trading import TradingService
from .yieldcalc import compound_projection, dca_backtest

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
MAX_BODY_BYTES = 512 * 1024
RATE_LIMIT_PER_MIN = 300

_rate_lock = threading.Lock()
_rate_buckets: Dict[str, List[float]] = {}


class Ctx:
    def __init__(self, conn, session, params, body, query, headers, remote):
        self.conn = conn
        self.session = session
        self.params = params
        self.body = body if isinstance(body, dict) else {}
        self.query = query
        self.headers = headers
        self.remote = remote


class App:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.static_dir = STATIC_DIR
        self.started_at = time.time()
        self._metrics_lock = threading.Lock()
        self.counters = {"requests_total": 0, "responses_2xx": 0, "responses_4xx": 0, "responses_5xx": 0,
                         "orders_placed": 0, "orders_filled": 0, "orders_rejected": 0, "login_success": 0, "login_failed": 0}
        self._ensure_db()

    def _count(self, key: str, delta: int = 1):
        with self._metrics_lock:
            self.counters[key] = self.counters.get(key, 0) + delta

    def metrics_snapshot(self) -> dict:
        with self._metrics_lock:
            c = dict(self.counters)
        c["uptime_seconds"] = int(time.time() - self.started_at)
        c["version"] = __version__
        return c

    def _ensure_db(self):
        conn = init_db(self.db_path)
        conn.close()

    # ------------------------------------------------------------ utilities
    def _rate_check(self, key: str):
        now = time.time()
        with _rate_lock:
            bucket = [t for t in _rate_buckets.get(key, []) if now - t < 60]
            if len(bucket) >= RATE_LIMIT_PER_MIN:
                raise ApiError(429, "rate_limited", "too many requests; slow down")
            bucket.append(now)
            _rate_buckets[key] = bucket

    def _int(self, value, name: str, minimum: int = 0) -> int:
        if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
            raise ApiError(422, "invalid_" + name, f"{name} must be an integer >= {minimum}")
        return value

    # -------------------------------------------------------------- dispatch
    def handle(self, method: str, raw_path: str, headers: Dict[str, str], raw_body: bytes,
               remote: str = "127.0.0.1") -> Tuple[int, Dict[str, str], bytes]:
        parsed = urlsplit(raw_path)
        path = parsed.path.rstrip("/") or "/"
        query = {k: v[0] for k, v in parse_qs(parsed.query).items()}
        headers = {k.lower(): v for k, v in (headers or {}).items()}

        # static dashboard
        if method == "GET" and not path.startswith("/api/"):
            return self._static(path)

        self._count("requests_total")
        conn = connect(self.db_path)
        try:
            if len(raw_body) > MAX_BODY_BYTES:
                raise ApiError(413, "payload_too_large", "request body exceeds 512KB")
            body = {}
            if raw_body:
                try:
                    body = json.loads(raw_body.decode("utf-8"))
                except Exception:
                    raise ApiError(400, "invalid_json", "request body must be valid JSON")
                if not isinstance(body, dict):
                    raise ApiError(400, "invalid_json", "request body must be a JSON object")

            token = None
            auth_header = headers.get("authorization", "")
            if auth_header.lower().startswith("bearer "):
                token = auth_header[7:].strip()
            session = authenticate(conn, token)

            if method == "GET" and path == "/api/v1/health":
                return self._json(200, self.health(conn))
            if method == "GET" and path == "/api/v1/ready":
                return self._json(200, self.ready(conn))
            if method == "GET" and path == "/api/v1/openapi.json":
                return self._openapi()
            if method == "POST" and path == "/api/v1/auth/login":
                data = login(conn, str(body.get("email", "")), str(body.get("password", "")), ip=remote,
                             totp_code=body.get("totp_code"))
                self._count("login_success")
                return self._json(200, data)
            if path == "/api/v1/me" and method == "GET":
                require(session, "viewer")
                return self._json(200, {"id": session["id"], "email": session["email"], "role": session["role"],
                                        **mfa_status(conn, session)})
            if path == "/api/v1/auth/logout" and method == "POST":
                require(session, "viewer")
                logout(conn, session)
                return self._json(200, {"logged_out": True})

            if session:
                self._rate_check(session.get("token_hash") or remote)
            else:
                self._rate_check("anon:" + remote)

            if not session:
                raise ApiError(401, "unauthenticated", "login required (Authorization: Bearer <token>)")

            data = self._route(conn, method, path, Ctx(conn, session, {}, body, query, headers, remote))
            if data is None:
                raise ApiError(404, "not_found", f"no route for {method} {path}")
            if isinstance(data, dict) and data.get("__raw__"):
                self._count("responses_2xx")
                hdrs = {"Content-Type": data.get("content_type", "application/octet-stream"),
                        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
                if data.get("filename"):
                    hdrs["Content-Disposition"] = 'attachment; filename="%s"' % data["filename"]
                return 200, hdrs, data["body"] if isinstance(data["body"], (bytes, bytearray)) else str(data["body"]).encode("utf-8")
            if isinstance(data, dict) and data.get("_order_event"):
                self._count(data.pop("_order_event"))
            self._count("responses_2xx")
            return self._json(200, data)
        except ApiError as exc:
            self._count("responses_5xx" if exc.status >= 500 else "responses_4xx")
            if exc.code == "invalid_credentials":
                self._count("login_failed")
            return self._json(exc.status, {"error": {"code": exc.code, "message": exc.message}})
        except Exception as exc:  # noqa: BLE001
            self._count("responses_5xx")
            return self._json(500, {"error": {"code": "internal_error", "message": str(exc)[:200]}})
        finally:
            conn.close()

    def health(self, conn) -> dict:
        try:
            conn.execute("SELECT 1").fetchone()
            db_ok = True
        except Exception:  # noqa: BLE001
            db_ok = False
        state = SystemService(conn).state()
        return {
            "status": "ok" if db_ok else "degraded",
            "version": __version__,
            "database": db_ok,
            "mode": state["mode"],
            "live_enabled": state["live_enabled"],
            "emergency_stop": state["emergency_stop"],
            "live_adapter": state["live_adapter"],
            "simulated_data": True,
        }

    def ready(self, conn) -> dict:
        ok = True
        try:
            conn.execute("SELECT 1").fetchone()
            migrations = [r["version"] for r in conn.execute("SELECT version FROM schema_migrations ORDER BY version")]
        except Exception:  # noqa: BLE001
            ok = False
            migrations = []
        return {"ready": ok, "database": ok, "migrations": migrations}

    def _openapi(self) -> Tuple[int, Dict[str, str], bytes]:
        path = os.path.join(os.path.dirname(STATIC_DIR), "openapi.json")
        if not os.path.isfile(path):
            raise ApiError(404, "openapi_not_found", "openapi specification is not available")
        with open(path, "rb") as fh:
            data = fh.read()
        return 200, {"Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store"}, data

    def _static(self, path: str) -> Tuple[int, Dict[str, str], bytes]:
        if path in ("/", "/index.html"):
            rel = "index.html"
        elif path.startswith("/static/"):
            rel = path[len("/static/"):]
        else:
            return 404, {"Content-Type": "text/plain"}, b"not found"
        full = os.path.normpath(os.path.join(self.static_dir, rel))
        if not full.startswith(os.path.normpath(self.static_dir)) or not os.path.isfile(full):
            return 404, {"Content-Type": "text/plain"}, b"not found"
        with open(full, "rb") as fh:
            data = fh.read()
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"
        return 200, {"Content-Type": ctype, "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
                     "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
                     "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"}, data

    def _json(self, status: int, obj) -> Tuple[int, Dict[str, str], bytes]:
        body = json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")
        return status, {"Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store",
                        "X-Content-Type-Options": "nosniff"}, body

    # ---------------------------------------------------------------- routes
    def _qfloat(self, query: dict, name: str):
        if name not in query or query[name] == "":
            return None
        try:
            return float(query[name])
        except (TypeError, ValueError):
            raise ApiError(422, "invalid_" + name, f"{name} must be a number")

    def _csv_export(self, conn, dataset: str) -> Tuple[int, Dict[str, str], bytes]:
        import csv as _csv
        import io as _io
        dataset = str(dataset or "orders").strip().lower()
        buf = _io.StringIO()
        w = _csv.writer(buf)
        if dataset == "orders":
            w.writerow(["id", "client_order_id", "symbol", "side", "qty", "order_type", "limit_price_minor",
                        "stop_price_minor", "time_in_force", "mode", "proposed_by", "status", "reason",
                        "filled_price_minor", "filled_qty", "fee_minor", "created_at", "filled_at"])
            for o in conn.execute("SELECT * FROM orders ORDER BY id"):
                w.writerow([o["id"], o["client_order_id"], o["symbol"], o["side"], o["qty"], o["order_type"],
                            o["limit_price_minor"], o["stop_price_minor"], o["time_in_force"], o["mode"], o["proposed_by"],
                            o["status"], o["reason"], o["filled_price_minor"], o["filled_qty"], o["fee_minor"],
                            o["created_at"], o["filled_at"]])
        elif dataset == "positions":
            w.writerow(["symbol", "qty", "avg_cost_minor", "price_minor", "value_minor", "cost_basis_minor",
                        "unrealised_pnl_minor", "stop_loss_minor", "take_profit_minor"])
            for p in PortfolioService(conn).snapshot()["positions"]:
                w.writerow([p["symbol"], p["qty"], p["avg_cost_minor"], p["price_minor"], p["value_minor"],
                            p["cost_basis_minor"], p["unrealised_pnl_minor"], p.get("stop_loss_minor"), p.get("take_profit_minor")])
        elif dataset == "trial-balance":
            w.writerow(["currency", "debits_minor", "credits_minor", "balanced"])
            for c in LedgerService(conn).trial_balance()["currencies"]:
                w.writerow([c["currency"], c["debits"], c["credits"], c["balanced"]])
        elif dataset == "snapshots":
            w.writerow(["id", "ts", "equity_minor", "cash_minor", "positions_value_minor", "source", "created_by"])
            for s_ in PortfolioService(conn).list_snapshots(1000):
                w.writerow([s_["id"], s_["ts"], s_["equity_minor"], s_["cash_minor"], s_["positions_value_minor"], s_["source"], s_["created_by"]])
        elif dataset == "journal":
            w.writerow(["entry_id", "ref", "description", "entry_status", "created_at", "account_code", "account_name",
                        "direction", "amount_minor", "currency"])
            for e in LedgerService(conn).list_entries(500):
                for p_ in e["postings"]:
                    w.writerow([e["id"], e["ref"], e["description"], e["status"], e["created_at"], p_["account_code"],
                                p_["account_name"], p_["direction"], p_["amount_minor"], p_["currency"]])
        else:
            raise ApiError(422, "invalid_dataset", "dataset must be orders, positions, trial-balance, snapshots or journal")
        return {"__raw__": True, "content_type": "text/csv; charset=utf-8",
                "filename": f"financial-system-{dataset}.csv", "body": buf.getvalue()}

    def _route(self, conn, method: str, path: str, ctx: Ctx):
        ledger = LedgerService(conn)
        trading = TradingService(conn)
        risk = RiskEngine(conn)
        policy = PolicyEngine(conn)
        system = SystemService(conn)
        market = SimulatedMarketData(conn)
        s = ctx.session
        b = ctx.body

        # ---- market microstructure + analytics (benchmark-driven)
        m = re.fullmatch(r"/api/v1/market/orderbook/([A-Za-z0-9._-]+)", path)
        if m and method == "GET":
            require(s, "viewer")
            depth = int(ctx.query.get("depth", "10")) if str(ctx.query.get("depth", "10")).isdigit() else 10
            return an.order_book(conn, m.group(1), depth)
        if path == "/api/v1/analytics/bond" and method == "POST":
            require(s, "viewer")
            return an.bond_analytics(b.get("face"), b.get("coupon_rate_pct"), b.get("years"), b.get("yield_pct", 0.0),
                                     freq=b.get("frequency", 2), accrued_days=b.get("accrued_days", 0), price=b.get("price"))
        if path == "/api/v1/analytics/option" and method == "POST":
            require(s, "viewer")
            return an.option_analytics(b.get("spot"), b.get("strike"), b.get("t_years"), b.get("rate_pct", 0.0),
                                       b.get("vol_pct"), option_type=b.get("option_type", "call"), market_price=b.get("market_price"))
        if path == "/api/v1/analytics/risk" and method == "GET":
            require(s, "viewer")
            days = int(ctx.query.get("days", "120")) if str(ctx.query.get("days", "120")).isdigit() else 120
            cm = an.correlation_matrix(conn, days=max(10, min(days, 365)))
            return {"correlation": cm, "portfolio": an.portfolio_risk(conn, days=max(10, min(days, 365))),
                    "kelly": an.kelly_and_risk_of_ruin(conn), "price_source": "simulated"}
        if path == "/api/v1/analytics/stress" and method == "POST":
            require(s, "viewer")
            return an.stress_test(conn, shocks=b.get("shocks"), scenario=b.get("scenario"))
        if path == "/api/v1/analytics/scenarios" and method == "GET":
            require(s, "viewer")
            return {"scenarios": an.DEFAULT_SCENARIOS}
        if path == "/api/v1/analytics/fire" and method == "POST":
            require(s, "viewer")
            return an.fire_projection(b.get("current_minor", 0), b.get("monthly_contribution_minor", 0),
                                      b.get("annual_return_pct", 5.0), b.get("annual_spend_minor"),
                                      b.get("withdrawal_rate_pct", 4.0), b.get("inflation_pct", 2.5))
        if path == "/api/v1/analytics/screener" and method == "GET":
            require(s, "viewer")
            limit = int(ctx.query.get("limit", "20")) if str(ctx.query.get("limit", "20")).isdigit() else 20
            return an.screener(conn, min_momentum_30d=self._qfloat(ctx.query, "min_momentum_30d"),
                               max_vol_pct=self._qfloat(ctx.query, "max_vol_pct"),
                               rsi_min=self._qfloat(ctx.query, "rsi_min"), rsi_max=self._qfloat(ctx.query, "rsi_max"),
                               limit=limit)
        if path == "/api/v1/reports/export" and method == "GET":
            require(s, "viewer")
            return self._csv_export(conn, ctx.query.get("dataset", "orders"))

        # ---- alert rules (Bloomberg/OpenBB-style user alerts)
        if path == "/api/v1/alert-rules" and method == "GET":
            require(s, "viewer")
            return {"rules": list_rules(conn)}
        if path == "/api/v1/alert-rules" and method == "POST":
            require(s, "trader")
            return create_rule(conn, s, b.get("name"), b.get("kind"), b.get("symbol"), b.get("threshold"))
        m = re.fullmatch(r"/api/v1/alert-rules/(\d+)", path)
        if m and method == "DELETE":
            require(s, "trader")
            return delete_rule(conn, s, int(m.group(1)))
        if path == "/api/v1/alert-rules/evaluate" and method == "POST":
            require(s, "trader")
            return evaluate_rules(conn, s)

        # ---- dividends (ledger income posting)
        if path == "/api/v1/ledger/dividend" and method == "POST":
            require(s, "trader")
            symbol = str(b.get("symbol") or "").strip().upper()
            if not conn.execute("SELECT 1 FROM instruments WHERE symbol = ?", (symbol,)).fetchone():
                raise ApiError(404, "instrument_not_found", f"instrument '{symbol}' is not registered")
            amount = b.get("amount_minor")
            if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
                raise ApiError(422, "invalid_amount", "amount_minor must be a positive integer")
            ref = str(b.get("ref") or ("dividend-%s-%s" % (symbol, iso_now()[:10])))[:80]
            entry = LedgerService(conn).post_entry(
                ref, f"Dividend income: {symbol}", [
                    {"account_code": "1000", "direction": "debit", "amount_minor": amount},
                    {"account_code": "4000", "direction": "credit", "amount_minor": amount}], s["email"])
            audit(conn, s["email"], "dividend.posted", {"symbol": symbol, "amount_minor": amount, "entry_id": entry["id"], "ref": ref})
            return entry

        # ---- MFA (self-service)
        if path == "/api/v1/auth/mfa" and method == "GET":
            require(s, "viewer")
            return mfa_status(conn, s)
        if path == "/api/v1/auth/mfa/enroll" and method == "POST":
            require(s, "viewer")
            return mfa_enroll(conn, s)
        if path == "/api/v1/auth/mfa/activate" and method == "POST":
            require(s, "viewer")
            return mfa_activate(conn, s, str(b.get("totp_code", "")))
        if path == "/api/v1/auth/mfa/disable" and method == "POST":
            require(s, "viewer")
            return mfa_disable(conn, s, str(b.get("totp_code", "")))

        # ---- position protections / circuit breaker
        m = re.fullmatch(r"/api/v1/positions/([A-Za-z0-9._-]+)/protection", path)
        if m and method == "PUT":
            require(s, "trader")
            return trading.set_protection(s, m.group(1), b.get("stop_loss_minor"), b.get("take_profit_minor"))
        if path == "/api/v1/risk/protections/evaluate" and method == "POST":
            require(s, "trader")
            return trading.evaluate_protections(s)
        if path == "/api/v1/risk/circuit-breaker/reset" and method == "POST":
            return risk.reset_circuit_breaker(s, str(b.get("reason", "")))

        # ---- AI Intelligence engine
        if path == "/api/v1/ai/status" and method == "GET":
            require(s, "viewer")
            return AIIntelligenceService(conn).status()
        m = re.fullmatch(r"/api/v1/ai/features/([A-Za-z0-9._-]+)", path)
        if m and method == "GET":
            require(s, "viewer")
            from .ai.features import feature_vector
            return feature_vector(conn, m.group(1))
        m = re.fullmatch(r"/api/v1/ai/regime/([A-Za-z0-9._-]+)", path)
        if m and method == "GET":
            require(s, "viewer")
            from .ai.regime import regime_for
            return regime_for(conn, m.group(1))
        m = re.fullmatch(r"/api/v1/ai/analyze/([A-Za-z0-9._-]+)", path)
        if m and method == "GET":
            require(s, "viewer")
            return AIIntelligenceService(conn).analyze(m.group(1))
        m = re.fullmatch(r"/api/v1/ai/risk-forecast/([A-Za-z0-9._-]+)", path)
        if m and method == "GET":
            require(s, "viewer")
            from .ai.riskforecast import forecast
            return forecast(conn, m.group(1))
        if path == "/api/v1/ai/optimize" and method == "GET":
            require(s, "viewer")
            return AIIntelligenceService(conn).optimize()
        if path == "/api/v1/ai/attribution" and method == "GET":
            require(s, "viewer")
            return AIIntelligenceService(conn).attribution()
        if path == "/api/v1/ai/hypotheses" and method == "GET":
            require(s, "viewer")
            return {"hypotheses": AIIntelligenceService(conn).hypotheses()}
        if path == "/api/v1/ai/backtests" and method == "GET":
            require(s, "viewer")
            from .ai.backtest import list_backtests
            return {"backtests": list_backtests(conn)}
        if path == "/api/v1/ai/backtests" and method == "POST":
            require(s, "viewer")
            return AIIntelligenceService(conn).run_backtest(
                s, b.get("strategy"), b.get("symbol"), days=b.get("days", 180),
                fee_bps=b.get("fee_bps", 10), slippage_bps=b.get("slippage_bps", 5),
                spread_bps=b.get("spread_bps", 5), capital_minor=b.get("capital_minor", 100000),
                dca_daily_minor=b.get("dca_daily_minor"))
        if path == "/api/v1/ai/experiments" and method == "POST":
            require(s, "trader")
            return AIIntelligenceService(conn).train_challenger(
                s, b.get("symbol"), name=str(b.get("name", "")), lookback=b.get("lookback", 400), seed=b.get("seed", 42))
        if path == "/api/v1/ai/models" and method == "GET":
            require(s, "viewer")
            return {"models": ai_models.list_models(conn, status=ctx.query.get("status") or None)}
        m = re.fullmatch(r"/api/v1/ai/models/(\d+)", path)
        if m and method == "GET":
            require(s, "viewer")
            return ai_models.get(conn, int(m.group(1)))
        m = re.fullmatch(r"/api/v1/ai/models/(\d+)/promote", path)
        if m and method == "POST":
            return ai_models.promote(conn, s, int(m.group(1)), reason=str(b.get("reason", "")))
        if path == "/api/v1/ai/proposals" and method == "GET":
            require(s, "viewer")
            return {"proposals": AIIntelligenceService(conn).list_proposals()}
        if path == "/api/v1/ai/proposals" and method == "POST":
            require(s, "trader")
            return AIIntelligenceService(conn).propose(s, b.get("symbol"), side=b.get("side"), mode=b.get("mode", "paper"),
                                                       notional_minor=b.get("notional_minor"), qty=b.get("qty"))
        m = re.fullmatch(r"/api/v1/ai/proposals/(\d+)", path)
        if m and method == "GET":
            require(s, "viewer")
            return AIIntelligenceService(conn).get_proposal(int(m.group(1)))
        m = re.fullmatch(r"/api/v1/ai/proposals/(\d+)/approve", path)
        if m and method == "POST":
            require(s, "trader")
            return AIIntelligenceService(conn).approve(s, int(m.group(1)))
        m = re.fullmatch(r"/api/v1/ai/proposals/(\d+)/reject", path)
        if m and method == "POST":
            require(s, "trader")
            return AIIntelligenceService(conn).reject(s, int(m.group(1)), reason=str(b.get("reason", "")))
        m = re.fullmatch(r"/api/v1/ai/proposals/(\d+)/execute", path)
        if m and method == "POST":
            require(s, "trader")
            return AIIntelligenceService(conn).execute(s, int(m.group(1)))
        if path == "/api/v1/ai/ask" and method == "POST":
            require(s, "viewer")
            limit = int(b.get("limit", 5)) if isinstance(b.get("limit", 5), int) else 5
            return AIIntelligenceService(conn).ask(b.get("question"), limit=limit)
        m = re.fullmatch(r"/api/v1/ai/research/([A-Za-z0-9._-]+)", path)
        if m and method == "GET":
            require(s, "viewer")
            return AIIntelligenceService(conn).research(m.group(1))

        # ---- observability / meta
        if path == "/api/v1/metrics" and method == "GET":
            require(s, "viewer")
            return self.metrics_snapshot()
        if path == "/api/v1/meta" and method == "GET":
            require(s, "viewer")
            return {"version": __version__, "live_adapter": "not-connected", "simulated_data": True,
                    "promotion_stages": [{"stage": g["stage"], "completed": bool(g["completed"])} for g in SystemService(conn).state()["promotion_gates"]]}

        # ---- users (admin)
        if path == "/api/v1/users" and method == "GET":
            require(s, "admin")
            return {"users": list_users(conn)}
        if path == "/api/v1/users" and method == "POST":
            require(s, "admin")
            return create_user(conn, b.get("email"), b.get("password"), b.get("role", "viewer"), actor=s["email"])
        m = re.fullmatch(r"/api/v1/users/(\d+)/role", path)
        if m and method == "PUT":
            return set_user_role(conn, s, int(m.group(1)), b.get("role"))
        m = re.fullmatch(r"/api/v1/users/(\d+)/disabled", path)
        if m and method == "PUT":
            return set_user_disabled(conn, s, int(m.group(1)), bool(b.get("disabled")))

        # ---- alerts
        if path == "/api/v1/alerts" and method == "GET":
            require(s, "viewer")
            unack = str(ctx.query.get("unacknowledged", "")).lower() in ("1", "true", "yes")
            return {"alerts": list_alerts(conn, unacknowledged_only=unack)}
        m = re.fullmatch(r"/api/v1/alerts/(\d+)/acknowledge", path)
        if m and method == "POST":
            require(s, "trader")
            return acknowledge_alert(conn, s, int(m.group(1)))

        # ---- strategies
        if path == "/api/v1/strategies" and method == "GET":
            require(s, "viewer")
            return {"strategies": StrategyService(conn).list()}
        if path == "/api/v1/strategies" and method == "POST":
            require(s, "trader")
            return StrategyService(conn).create(s, b.get("name"), b.get("kind", "dca"), b.get("params"))
        m = re.fullmatch(r"/api/v1/strategies/(\d+)", path)
        if m and method == "GET":
            require(s, "viewer")
            return StrategyService(conn).get(int(m.group(1)))
        m = re.fullmatch(r"/api/v1/strategies/(\d+)/params", path)
        if m and method == "PUT":
            return StrategyService(conn).update_params(s, int(m.group(1)), b.get("params"))
        m = re.fullmatch(r"/api/v1/strategies/(\d+)/stages", path)
        if m and method == "POST":
            return StrategyService(conn).set_stage(s, int(m.group(1)), b.get("stage"), bool(b.get("completed")))
        m = re.fullmatch(r"/api/v1/strategies/(\d+)/backtest", path)
        if m and method == "POST":
            require(s, "viewer")
            return StrategyService(conn).backtest(s, int(m.group(1)), b.get("overrides"))
        if path == "/api/v1/backtests" and method == "GET":
            require(s, "viewer")
            return {"backtests": StrategyService(conn).backtests()}

        # ---- reconciliation
        if path == "/api/v1/reconciliation" and method == "GET":
            require(s, "viewer")
            return {"runs": ReconciliationService(conn).runs()}
        if path == "/api/v1/reconciliation" and method == "POST":
            require(s, "trader")
            return ReconciliationService(conn).reconcile(b.get("statement_ref"), b.get("lines"), s["email"],
                                                         source=str(b.get("source", "manual")))

        # ---- accounts
        if path == "/api/v1/accounts" and method == "GET":
            require(s, "viewer")
            return {"accounts": ledger.balances()}
        if path == "/api/v1/accounts" and method == "POST":
            require(s, "trader")
            return ledger.create_account(b.get("code"), b.get("name"), b.get("type"), b.get("currency", "GBP"), s["email"])
        m = re.fullmatch(r"/api/v1/accounts/([^/]+)/ledger", path)
        if m and method == "GET":
            require(s, "viewer")
            return {"account": ledger.account(m.group(1)), "postings": ledger.account_ledger(m.group(1))}

        # ---- journal entries / ledger
        if path == "/api/v1/journal-entries" and method == "GET":
            require(s, "viewer")
            return {"entries": ledger.list_entries()}
        if path == "/api/v1/journal-entries" and method == "POST":
            require(s, "trader")
            return ledger.post_entry(b.get("ref"), b.get("description"), b.get("lines"), s["email"])
        m = re.fullmatch(r"/api/v1/journal-entries/(\d+)", path)
        if m and method == "GET":
            require(s, "viewer")
            return ledger.get_entry(int(m.group(1)))
        m = re.fullmatch(r"/api/v1/journal-entries/(\d+)/reverse", path)
        if m and method == "POST":
            require(s, "trader")
            return ledger.reverse_entry(int(m.group(1)), b.get("ref"), b.get("reason", ""), s["email"])

        # ---- reports
        if path == "/api/v1/reports/trial-balance" and method == "GET":
            require(s, "viewer")
            return ledger.trial_balance()
        if path == "/api/v1/reports/balances" and method == "GET":
            require(s, "viewer")
            return {"balances": ledger.balances()}
        if path == "/api/v1/reports/balance-sheet" and method == "GET":
            require(s, "viewer")
            return balance_sheet(conn)

        # ---- market data
        if path == "/api/v1/instruments" and method == "GET":
            require(s, "viewer")
            return {"instruments": market.get_markets(), "source": "simulated"}
        m = re.fullmatch(r"/api/v1/prices/([A-Za-z0-9._-]+)", path)
        if m and method == "GET":
            require(s, "viewer")
            return market.get_ticker(m.group(1))
        m = re.fullmatch(r"/api/v1/prices/([A-Za-z0-9._-]+)/candles", path)
        if m and method == "GET":
            require(s, "viewer")
            days = int(ctx.query.get("days", "30")) if str(ctx.query.get("days", "30")).isdigit() else 30
            return {"symbol": m.group(1).upper(), "candles": market.get_candles(m.group(1), max(2, min(days, 365)))}
        m = re.fullmatch(r"/api/v1/rates/([A-Za-z]{3,5})/([A-Za-z]{3,5})", path)
        if m and method == "GET":
            require(s, "viewer")
            return {"base": m.group(1).upper(), "quote": m.group(2).upper(),
                    "rate": market.fx_rate(m.group(1), m.group(2)), "source": "simulated"}

        # ---- orders / trading
        if path == "/api/v1/orders" and method == "GET":
            require(s, "viewer")
            return {"orders": trading.list_orders()}
        if path == "/api/v1/orders" and method == "POST":
            require(s, "trader")
            order = trading.place_order(s, b)
            order["_order_event"] = {"filled": "orders_filled", "risk_rejected": "orders_rejected",
                                     "policy_rejected": "orders_rejected", "rejected": "orders_rejected"}.get(order.get("status"), "orders_placed")
            return order
        if path == "/api/v1/orders/evaluate-triggers" and method == "POST":
            require(s, "trader")
            return trading.evaluate_triggers(s)
        m = re.fullmatch(r"/api/v1/orders/(\d+)", path)
        if m and method == "GET":
            require(s, "viewer")
            return trading.get_order(int(m.group(1)))
        m = re.fullmatch(r"/api/v1/orders/(\d+)/cancel", path)
        if m and method == "POST":
            require(s, "trader")
            return trading.cancel_order(s, int(m.group(1)))

        # ---- portfolio
        if path == "/api/v1/portfolio" and method == "GET":
            require(s, "viewer")
            return PortfolioService(conn).snapshot()
        if path == "/api/v1/portfolio/snapshot" and method == "POST":
            require(s, "trader")
            snap = PortfolioService(conn).take_snapshot("manual", s["email"])
            audit(conn, s["email"], "portfolio.snapshot_taken", {"snapshot_id": snap["id"], "equity_minor": snap["equity_minor"]})
            return snap
        if path == "/api/v1/portfolio/snapshots" and method == "GET":
            require(s, "viewer")
            limit = int(ctx.query.get("limit", "200")) if str(ctx.query.get("limit", "200")).isdigit() else 200
            return {"snapshots": PortfolioService(conn).list_snapshots(limit)}
        if path == "/api/v1/reports/performance" and method == "GET":
            require(s, "viewer")
            return performance_from_snapshots(conn)

        # ---- risk
        if path == "/api/v1/risk/status" and method == "GET":
            require(s, "viewer")
            return risk.risk_status()
        if path == "/api/v1/risk/limits" and method == "GET":
            require(s, "viewer")
            return {"limits": risk.get_limits(conn)}
        if path == "/api/v1/risk/limits" and method == "PUT":
            policy.evaluate_limit_change(s, proposed_by=str(b.get("proposed_by", "human")))
            return risk.set_limit(b.get("scope"), b.get("key"), b.get("value_minor"), s["email"])

        # ---- system
        if path == "/api/v1/system/state" and method == "GET":
            require(s, "viewer")
            return system.state()
        if path == "/api/v1/system/mode" and method == "POST":
            return system.set_mode(s, b.get("mode"))
        if path == "/api/v1/system/promotion" and method == "POST":
            return system.set_promotion_stage(s, b.get("stage"), bool(b.get("completed")))
        if path == "/api/v1/system/live-mode" and method == "POST":
            if b.get("enable") is True:
                return system.enable_live_mode(s, str(b.get("confirm", "")))
            return system.disable_live_mode(s)
        if path == "/api/v1/system/emergency-stop" and method == "POST":
            return system.set_emergency_stop(s, bool(b.get("active")), str(b.get("reason", "")))
        if path == "/api/v1/system/terms" and method == "POST":
            return system.set_terms(s, str(b.get("version", "")), bool(b.get("disclosures_acknowledged")))

        # ---- audit
        if path == "/api/v1/audit" and method == "GET":
            require(s, "viewer")
            limit = int(ctx.query.get("limit", "100")) if str(ctx.query.get("limit", "100")).isdigit() else 100
            rows = [dict(r) for r in conn.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (min(max(limit, 1), 500),))]
            return {"audit": rows}
        if path == "/api/v1/audit/verify" and method == "GET":
            require(s, "viewer")
            valid, checked, bad = verify_audit_chain(conn)
            return {"valid": valid, "records_checked": checked, "first_bad_id": bad}

        # ---- yield & simulation
        if path == "/api/v1/yield/projection" and method == "POST":
            require(s, "viewer")
            return compound_projection(
                self._int(b.get("principal_minor", 0), "principal_minor", 0),
                float(b.get("annual_rate_pct", 0)),
                float(b.get("years", 1)),
                str(b.get("compounding", "monthly")),
                self._int(b.get("monthly_contribution_minor", 0), "monthly_contribution_minor", 0),
                self._int(b.get("fee_bps", 0), "fee_bps", 0),
                float(b.get("inflation_pct", 0.0)),
            )
        if path == "/api/v1/backtests/dca" and method == "POST":
            require(s, "viewer")
            return dca_backtest(conn, str(b.get("symbol", "BTC")).upper(),
                                self._int(b.get("daily_minor", 100), "daily_minor", 1),
                                self._int(b.get("days", 90), "days", 2),
                                self._int(b.get("fee_bps", 10), "fee_bps", 0))

        return None


class Handler(BaseHTTPRequestHandler):
    server_version = "FinancialSystem/" + __version__
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # structured request log without query strings or tokens
        try:
            msg = fmt % args
            sys_stderr = __import__("sys").stderr
            sys_stderr.write(json.dumps({"component": "http", "event": "request", "detail": str(msg).split("?")[0][:200]}) + "\n")
        except Exception:  # noqa: BLE001
            return

    def _serve(self, method: str):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length > 0 else b""
        try:
            status, headers, body = self.server.app.handle(method, self.path, dict(self.headers.items()), raw,
                                                           remote=self.client_address[0])
        except Exception as exc:  # noqa: BLE001
            status, headers, body = 500, {"Content-Type": "application/json"}, json.dumps(
                {"error": {"code": "internal_error", "message": str(exc)[:200]}}).encode()
        self.send_response(status)
        for k, v in headers.items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._serve("GET")

    def do_POST(self):
        self._serve("POST")

    def do_PUT(self):
        self._serve("PUT")

    def do_DELETE(self):
        self._serve("DELETE")


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, addr, app: App):
        self.app = app
        super().__init__(addr, Handler)


def make_server(db_path: str, host: str = "127.0.0.1", port: int = 8080) -> Server:
    app = App(db_path)
    return Server((host, port), app)


def create_admin(db_path: str, email: str, password: str, actor: str = "cli") -> dict:
    app = App(db_path)  # ensures schema
    conn = connect(db_path)
    try:
        return create_user(conn, email, password, "admin", actor=actor)
    finally:
        conn.close()
    _ = app
