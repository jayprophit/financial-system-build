"""Tests for the finishing pass: TOTP MFA, drawdown circuit breaker, asset-class
concentration, position protections, exchange-adapter contract and backup/restore."""

import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from test_financial_system import ADMIN, TRADER, VIEWER, ApiTestCase  # noqa: E402

from financial_system.adapters import (ExchangeAdapter, NullExchangeAdapter,  # noqa: E402
                                       SimulatedExchangeAdapter)
from financial_system.auth import totp_code  # noqa: E402
from financial_system.backup import backup_db, restore_db  # noqa: E402
from financial_system.db import connect  # noqa: E402
from financial_system.marketdata import SimulatedMarketData  # noqa: E402
from financial_system.store_audit import ApiError, iso_now  # noqa: E402
from financial_system.trading import TradingService  # noqa: E402


class _FakeLiveAdapter(ExchangeAdapter):
    name = "fake-contract-adapter"
    simulated = True

    def __init__(self):
        self.calls = []

    def place_order(self, order):
        self.calls.append(order)
        return {"id": "FAKE-1", "status": "accepted", "simulated": True}

    cancel_order = get_order = get_market = None  # not used by the routing test


class TestMfa(ApiTestCase):
    def test_totp_enroll_activate_login_and_disable(self):
        status, status0 = self.call("GET", "/api/v1/auth/mfa", tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertFalse(status0["mfa_enabled"])
        status, enroll = self.call("POST", "/api/v1/auth/mfa/enroll", {}, tok=self.viewer)
        self.assertEqual(status, 200)
        secret = enroll["secret"]
        self.assertTrue(enroll["otpauth_uri"].startswith("otpauth://totp/"))
        self.assertEqual(self.call("POST", "/api/v1/auth/mfa/activate", {"totp_code": "000000"}, tok=self.viewer)[0], 401)
        self.assertEqual(self.call("POST", "/api/v1/auth/mfa/activate", {"totp_code": totp_code(secret)}, tok=self.viewer)[0], 200)
        # login now requires the code
        status, data = self.call("POST", "/api/v1/auth/login", {"email": VIEWER[0], "password": VIEWER[1]})
        self.assertEqual(status, 401)
        self.assertEqual(data["error"]["code"], "mfa_required")
        status, data = self.call("POST", "/api/v1/auth/login", {"email": VIEWER[0], "password": VIEWER[1], "totp_code": "111111"})
        self.assertEqual(status, 401)
        self.assertEqual(data["error"]["code"], "invalid_totp")
        status, login = self.call("POST", "/api/v1/auth/login", {"email": VIEWER[0], "password": VIEWER[1], "totp_code": totp_code(secret)})
        self.assertEqual(status, 200)
        tok = login["token"]
        status, me = self.call("GET", "/api/v1/me", tok=tok)
        self.assertTrue(me["mfa_enabled"])
        # disable requires a valid code
        self.assertEqual(self.call("POST", "/api/v1/auth/mfa/disable", {"totp_code": "000000"}, tok=tok)[0], 401)
        self.assertEqual(self.call("POST", "/api/v1/auth/mfa/disable", {"totp_code": totp_code(secret)}, tok=tok)[0], 200)
        status, _ = self.call("POST", "/api/v1/auth/login", {"email": VIEWER[0], "password": VIEWER[1]})
        self.assertEqual(status, 200)

    def test_totp_rejects_old_codes(self):
        from financial_system.auth import totp_secret, verify_totp
        secret = totp_secret()
        now = time.time()
        old = totp_code(secret, at=now - 300)
        self.assertFalse(verify_totp(secret, old, at=now))
        self.assertTrue(verify_totp(secret, totp_code(secret, at=now), at=now))


class TestCircuitBreakerAndConcentration(ApiTestCase):
    def test_drawdown_trips_circuit_breaker_blocks_buys_and_admin_resets(self):
        conn = connect(self.db)
        conn.execute("UPDATE system_state SET value = '10000000' WHERE key = 'peak_equity_minor'")
        conn.close()
        status, order = self.order(client_order_id="cb-1")
        self.assertEqual(order["status"], "risk_rejected")
        self.assertIn("circuit_breaker_active", order["reason"])
        _, risk = self.call("GET", "/api/v1/risk/status", tok=self.viewer)
        self.assertTrue(risk["circuit_breaker"])
        self.assertGreater(risk["drawdown_pct"], 15)
        _, alerts = self.call("GET", "/api/v1/alerts", tok=self.viewer)
        self.assertTrue(any(a["code"] == "circuit_breaker" and a["severity"] == "critical" for a in alerts["alerts"]))
        # trader cannot reset
        self.assertEqual(self.call("POST", "/api/v1/risk/circuit-breaker/reset", {"reason": "x"}, tok=self.trader)[0], 403)
        status, risk2 = self.call("POST", "/api/v1/risk/circuit-breaker/reset", {"reason": "reviewed"}, tok=self.admin)
        self.assertEqual(status, 200)
        self.assertFalse(risk2["circuit_breaker"])
        _, audit = self.call("GET", "/api/v1/audit?limit=3", tok=self.viewer)
        self.assertTrue(any(a["action"] == "risk.circuit_breaker_reset" for a in audit["audit"]))

    def test_asset_class_concentration_limit_rejects_buy(self):
        status, res = self.call("PUT", "/api/v1/risk/limits",
                                {"scope": "global", "key": "max_asset_class_pct", "value_minor": 1}, tok=self.admin)
        self.assertEqual(status, 200)
        _, order = self.order(client_order_id="conc-1", qty=0.001)  # ~2.5% of equity in crypto > 1%
        self.assertEqual(order["status"], "risk_rejected")
        self.assertIn("max_asset_class_concentration_exceeded", order["reason"])
        self.assertIn("crypto", order["reason"])

    def test_peak_equity_is_tracked(self):
        _, risk = self.call("GET", "/api/v1/risk/status", tok=self.viewer)
        self.assertEqual(risk["peak_equity_minor"], risk["equity_minor"])
        self.assertEqual(risk["drawdown_pct"], 0.0)


class TestProtections(ApiTestCase):
    def test_stop_loss_triggers_paper_sell(self):
        _, order = self.order(client_order_id="sl-buy", qty=0.001)
        self.assertEqual(order["status"], "filled")
        _, ticker = self.call("GET", "/api/v1/prices/BTC", tok=self.viewer)
        status, pos = self.call("PUT", "/api/v1/positions/BTC/protection",
                                {"stop_loss_minor": ticker["price_minor"] + 1, "take_profit_minor": None}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertEqual(pos["stop_loss_minor"], ticker["price_minor"] + 1)
        status, ev = self.call("POST", "/api/v1/risk/protections/evaluate", {}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertEqual(len(ev["triggered"]), 1)
        self.assertEqual(ev["triggered"][0]["trigger"], "stop_loss")
        self.assertEqual(ev["triggered"][0]["order"]["status"], "filled")
        _, portfolio = self.call("GET", "/api/v1/portfolio", tok=self.viewer)
        self.assertEqual(portfolio["positions"], [])
        # replaying the same day is idempotent (order keyed by day)
        self.assertEqual(self.call("POST", "/api/v1/risk/protections/evaluate", {}, tok=self.trader)[0], 200)

    def test_take_profit_triggers_and_validation(self):
        self.order(client_order_id="tp-buy", symbol="SPY", qty=0.2)
        status, _ = self.call("PUT", "/api/v1/positions/SPY/protection", {"take_profit_minor": 1}, tok=self.trader)
        self.assertEqual(status, 200)
        _, ev = self.call("POST", "/api/v1/risk/protections/evaluate", {}, tok=self.trader)
        self.assertEqual(ev["triggered"][0]["trigger"], "take_profit")
        self.assertEqual(self.call("PUT", "/api/v1/positions/NOPE/protection", {"stop_loss_minor": 1}, tok=self.trader)[0], 404)
        self.assertEqual(self.call("PUT", "/api/v1/positions/SPY/protection", {}, tok=self.trader)[0], 404)
        self.assertEqual(self.call("POST", "/api/v1/risk/protections/evaluate", {}, tok=self.viewer)[0], 403)


class TestAdapterContract(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="fs-adapt-")
        self.db = os.path.join(self.tmp, "a.db")
        self.app = __import__("financial_system.api", fromlist=["App"]).App(self.db)
        from financial_system.api import create_admin
        create_admin(self.db, *ADMIN)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_null_adapter_refuses_every_capability(self):
        a = NullExchangeAdapter()
        self.assertFalse(a.simulated)
        for method, args in [("get_markets", ()), ("get_ticker", ("BTC",)), ("get_orderbook", ("BTC",)),
                             ("get_candles", ("BTC", 5)), ("get_balance", ()), ("get_positions", ()),
                             ("place_order", ({"symbol": "BTC", "side": "buy", "qty": 1},)),
                             ("cancel_order", ("X",)), ("get_order", ("X",)), ("get_open_orders", ()),
                             ("get_trade_history", ())]:
            with self.assertRaises(ApiError) as ctx:
                getattr(a, method)(*args)
            self.assertEqual(ctx.exception.code, "live_not_connected")

    def test_simulated_adapter_full_contract(self):
        conn = connect(self.db)
        a = SimulatedExchangeAdapter(SimulatedMarketData(conn))
        self.assertTrue(a.simulated)
        self.assertTrue(a.get_markets())
        t = a.get_ticker("BTC")
        self.assertEqual(t["adapter"], "simulated-sandbox")
        book = a.get_orderbook("BTC", 5)
        self.assertEqual(len(book["bids"]), 5)
        self.assertLess(book["bids"][0]["price_minor"], book["asks"][0]["price_minor"])
        self.assertTrue(a.get_candles("BTC", 4))
        self.assertTrue(a.get_balance())
        self.assertEqual(a.get_positions(), [])
        rec = a.place_order({"symbol": "BTC", "side": "buy", "qty": 0.01})
        self.assertEqual(rec["status"], "filled")
        self.assertEqual(a.get_order(rec["id"])["id"], rec["id"])
        self.assertTrue(a.get_trade_history())
        self.assertEqual(a.get_open_orders(), [])
        with self.assertRaises(ApiError) as ctx:
            a.cancel_order(rec["id"])
        self.assertEqual(ctx.exception.code, "already_filled")
        with self.assertRaises(ApiError):
            a.place_order({"symbol": "BTC", "side": "hold", "qty": 1})
        conn.close()

    def test_live_route_uses_injected_adapter_but_labels_it_simulated(self):
        conn = connect(self.db)
        from financial_system.ledger import LedgerService
        LedgerService(conn).post_entry("adapt-open", "opening", [
            {"account_code": "1000", "direction": "debit", "amount_minor": 100000},
            {"account_code": "2000", "direction": "credit", "amount_minor": 100000}], ADMIN[0])
        fake = _FakeLiveAdapter()
        svc = TradingService(conn, live_adapter=fake)
        fake_session = {"id": 1, "email": ADMIN[0], "role": "admin"}
        # not enabled yet → policy rejects before adapter call
        order = svc.place_order(fake_session, {"client_order_id": "live-inj-0", "symbol": "BTC", "side": "buy",
                                               "qty": 0.001, "mode": "live"})
        self.assertEqual(order["status"], "policy_rejected")
        self.assertEqual(fake.calls, [])
        # complete the gates, enable live, then routing reaches the injected simulated adapter
        conn.execute("UPDATE promotion_gates SET completed = 1")
        conn.execute("UPDATE system_state SET value = 'true' WHERE key = 'live_enabled'")
        order = svc.place_order(fake_session, {"client_order_id": "live-inj-1", "symbol": "BTC", "side": "buy",
                                               "qty": 0.001, "mode": "live"})
        self.assertEqual(order["status"], "accepted")
        self.assertIn("SIMULATED", order["reason"])
        self.assertEqual(len(fake.calls), 1)
        conn.close()


class TestBackupRestore(ApiTestCase):
    def test_backup_and_restore_roundtrip_and_corruption_refused(self):
        self.order(client_order_id="bk-1")
        bak = os.path.join(self.tmp, "backup.db")
        info = backup_db(self.db, bak)
        self.assertEqual(info["integrity"], "ok")
        self.assertTrue(os.path.exists(bak))
        restored = os.path.join(self.tmp, "restored.db")
        rinfo = restore_db(restored, bak)
        self.assertEqual(rinfo["integrity"], "ok")
        conn = sqlite3.connect(restored)
        n = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        conn.close()
        self.assertEqual(n, 1)
        bad = os.path.join(self.tmp, "bad.db")
        with open(bad, "wb") as fh:
            fh.write(b"not a database")
        with self.assertRaises(ApiError) as ctx:
            restore_db(os.path.join(self.tmp, "x.db"), bad)
        self.assertEqual(ctx.exception.code, "backup_integrity_failed")
        with self.assertRaises(ApiError) as ctx:
            backup_db(os.path.join(self.tmp, "missing.db"), os.path.join(self.tmp, "o.db"))
        self.assertEqual(ctx.exception.code, "database_not_found")

    def test_backup_cli_commands(self):
        import io
        from contextlib import redirect_stdout
        from financial_system.__main__ import main
        bak = os.path.join(self.tmp, "cli-backup.db")
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(main(["backup", "--db", self.db, "--out", bak]), 0)
        self.assertEqual(json.loads(buf.getvalue())["integrity"], "ok")
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(main(["restore", "--db", os.path.join(self.tmp, "cli-restored.db"), "--input", bak]), 0)
        self.assertEqual(json.loads(buf.getvalue())["integrity"], "ok")


if __name__ == "__main__":
    unittest.main()
