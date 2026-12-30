"""Full-stack tests for the completed build: admin, alerts, reconciliation,
strategies/backtests, reports, observability, OpenAPI and frontend assets."""

import http.client
import json
import os
import sys
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from test_financial_system import ADMIN, TRADER, VIEWER, ApiTestCase  # noqa: E402

from financial_system.api import make_server  # noqa: E402


class TestPlatform(ApiTestCase):
    def test_ready_meta_and_migrations(self):
        status, ready = self.call("GET", "/api/v1/ready")
        self.assertEqual(status, 200)
        self.assertTrue(ready["ready"])
        self.assertEqual(ready["migrations"], ["001_init", "002_fullstack", "003_risk_mfa", "004_ai", "005_dashboard", "006_benchmark", "007_blockers"])
        status, meta = self.call("GET", "/api/v1/meta", tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertEqual(meta["live_adapter"], "not-connected")
        self.assertTrue(meta["simulated_data"])
        self.assertEqual(len(meta["promotion_stages"]), 7)

    def test_openapi_and_metrics(self):
        status, headers, body = self.app.handle("GET", "/api/v1/openapi.json", {}, b"")
        self.assertEqual(status, 200)
        spec = json.loads(body)
        self.assertEqual(spec["openapi"], "3.1.0")
        self.assertIn("/api/v1/orders", spec["paths"])
        self.order(client_order_id="m-1")
        self.assertEqual(self.order(client_order_id="m-2", qty=5.0)[1]["status"], "risk_rejected")
        status, metrics = self.call("GET", "/api/v1/metrics", tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertGreater(metrics["requests_total"], 0)
        self.assertEqual(metrics["orders_filled"], 1)
        self.assertGreaterEqual(metrics["orders_rejected"], 1)

    def test_invalid_json_and_unknown_route_and_large_body(self):
        status, _h, _b = self.app.handle("POST", "/api/v1/auth/login", {}, b"{not json", remote=self.ip)
        self.assertEqual(status, 400)
        status, _h, body = self.app.handle("GET", "/api/v1/nope", {"Authorization": "Bearer " + self.viewer}, b"", remote=self.ip)
        self.assertEqual(status, 404)
        status, _h, body = self.app.handle("POST", "/api/v1/journal-entries", {"Authorization": "Bearer " + self.trader},
                                           b"{" + b" " * (600 * 1024) + b"}", remote=self.ip)
        self.assertEqual(status, 413)

    def test_login_rate_limit(self):
        ip = "172.16.99.99"
        for _ in range(10):
            status, _ = self.call("POST", "/api/v1/auth/login", {"email": ADMIN[0], "password": "wrong-password"}, remote=ip)
            self.assertEqual(status, 401)
        status, data = self.call("POST", "/api/v1/auth/login", {"email": ADMIN[0], "password": ADMIN[1]}, remote=ip)
        self.assertEqual(status, 429)
        self.assertEqual(data["error"]["code"], "rate_limited")


class TestUsersAdmin(ApiTestCase):
    def test_admin_can_list_create_and_change_users(self):
        status, data = self.call("POST", "/api/v1/users", {"email": "analyst@test.local", "password": "analyst-pass-1", "role": "viewer"}, tok=self.admin)
        self.assertEqual(status, 200)
        uid = data["id"]
        status, users = self.call("GET", "/api/v1/users", tok=self.admin)
        self.assertEqual(status, 200)
        self.assertIn("analyst@test.local", [u["email"] for u in users["users"]])
        status, updated = self.call("PUT", "/api/v1/users/%d/role" % uid, {"role": "trader"}, tok=self.admin)
        self.assertEqual(status, 200)
        self.assertEqual(updated["role"], "trader")
        # demoted viewer cannot post entries
        self.assertEqual(self.call("POST", "/api/v1/journal-entries", {"ref": "x", "description": "x", "lines": [
            {"account_code": "1000", "direction": "debit", "amount_minor": 1},
            {"account_code": "2000", "direction": "credit", "amount_minor": 1}]}, tok=self.viewer)[0], 403)

    def test_non_admin_cannot_manage_users(self):
        self.assertEqual(self.call("GET", "/api/v1/users", tok=self.trader)[0], 403)
        self.assertEqual(self.call("POST", "/api/v1/users", {"email": "x@y.z", "password": "password1", "role": "admin"}, tok=self.trader)[0], 403)
        self.assertEqual(self.call("PUT", "/api/v1/users/1/role", {"role": "viewer"}, tok=self.trader)[0], 403)

    def test_disable_user_revokes_sessions_and_blocks_login(self):
        tok = self.login(*TRADER)
        _, users = self.call("GET", "/api/v1/users", tok=self.admin)
        trader = next(u for u in users["users"] if u["email"] == TRADER[0])
        status, res = self.call("PUT", "/api/v1/users/%d/disabled" % trader["id"], {"disabled": True}, tok=self.admin)
        self.assertEqual(status, 200)
        self.assertTrue(res["disabled"])
        self.assertEqual(self.call("GET", "/api/v1/me", tok=tok)[0], 401)
        status, data = self.call("POST", "/api/v1/auth/login", {"email": TRADER[0], "password": TRADER[1]})
        self.assertEqual(status, 403)
        self.assertEqual(data["error"]["code"], "account_disabled")

    def test_admin_cannot_disable_or_demote_self(self):
        _, me = self.call("GET", "/api/v1/me", tok=self.admin)
        status, _ = self.call("PUT", "/api/v1/users/%d/disabled" % me["id"], {"disabled": True}, tok=self.admin)
        self.assertEqual(status, 409)
        status, _ = self.call("PUT", "/api/v1/users/%d/role" % me["id"], {"role": "viewer"}, tok=self.admin)
        self.assertEqual(status, 409)


class TestAlerts(ApiTestCase):
    def test_risk_rejection_creates_alert_and_trader_can_acknowledge(self):
        self.order(client_order_id="alert-1", qty=5.0)
        status, alerts = self.call("GET", "/api/v1/alerts?unacknowledged=true", tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertTrue(any(a["code"] == "risk_rejection" for a in alerts["alerts"]))
        alert = alerts["alerts"][0]
        self.assertEqual(self.call("POST", "/api/v1/alerts/%d/acknowledge" % alert["id"], {}, tok=self.viewer)[0], 403)
        status, ack = self.call("POST", "/api/v1/alerts/%d/acknowledge" % alert["id"], {}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertTrue(ack["acknowledged"])

    def test_emergency_stop_creates_critical_alert(self):
        self.call("POST", "/api/v1/system/emergency-stop", {"active": True, "reason": "drill"}, tok=self.admin)
        _, alerts = self.call("GET", "/api/v1/alerts", tok=self.viewer)
        self.assertTrue(any(a["code"] == "emergency_stop" and a["severity"] == "critical" for a in alerts["alerts"]))


class TestReconciliation(ApiTestCase):
    def test_clean_reconciliation_matches_ledger(self):
        status, report = self.call("POST", "/api/v1/reconciliation", tok=self.trader, body={
            "statement_ref": "stmt-1",
            "lines": [{"ref": "opening-1", "direction": "inflow", "amount_minor": 100000}]})
        self.assertEqual(status, 200)
        self.assertTrue(report["reconciled"])
        self.assertEqual(len(report["matched"]), 1)
        self.assertEqual(report["difference_minor"], 0)

    def test_reconciliation_reports_mismatch_and_missing(self):
        status, report = self.call("POST", "/api/v1/reconciliation", tok=self.trader, body={
            "statement_ref": "stmt-2",
            "lines": [
                {"ref": "opening-1", "direction": "inflow", "amount_minor": 90000},
                {"ref": "ghost-entry", "direction": "outflow", "amount_minor": 500},
            ]})
        self.assertEqual(status, 200)
        self.assertFalse(report["reconciled"])
        self.assertEqual(len(report["mismatched"]), 1)
        self.assertEqual(report["mismatched"][0]["difference_minor"], -10000)
        self.assertEqual(len(report["missing_internal"]), 1)
        self.assertEqual(report["missing_external"], [])
        self.assertEqual(report["difference_minor"], -10500)  # 89,500 statement vs 100,000 ledger
        status, runs = self.call("GET", "/api/v1/reconciliation", tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertEqual(len(runs["runs"]), 1)
        self.assertFalse(runs["runs"][0]["report"]["reconciled"])

    def test_reconciliation_validation_and_roles(self):
        self.assertEqual(self.call("POST", "/api/v1/reconciliation", {"statement_ref": "s", "lines": [{"ref": "a", "direction": "inflow", "amount_minor": 5}]}, tok=self.viewer)[0], 403)
        self.assertEqual(self.call("POST", "/api/v1/reconciliation", {"statement_ref": "s", "lines": [{"ref": "a", "direction": "sideways", "amount_minor": 5}]}, tok=self.trader)[0], 422)
        self.assertEqual(self.call("POST", "/api/v1/reconciliation", {"statement_ref": "s", "lines": []}, tok=self.trader)[0], 422)


class TestStrategies(ApiTestCase):
    def test_create_list_and_duplicate(self):
        status, st = self.call("POST", "/api/v1/strategies", {"name": "btc-dca", "kind": "dca"}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertEqual(st["status"], "research")
        self.assertEqual(len(st["stages"]), 7)
        self.assertFalse(st["promotion_complete"])
        self.assertEqual(self.call("POST", "/api/v1/strategies", {"name": "btc-dca", "kind": "dca"}, tok=self.trader)[0], 409)
        self.assertEqual(self.call("POST", "/api/v1/strategies", {"name": "x", "kind": "yolo"}, tok=self.trader)[0], 422)
        self.assertEqual(self.call("POST", "/api/v1/strategies", {"name": "viewer-strat", "kind": "dca"}, tok=self.viewer)[0], 403)
        _, listing = self.call("GET", "/api/v1/strategies", tok=self.viewer)
        self.assertIn("btc-dca", [s["name"] for s in listing["strategies"]])

    def test_params_update_and_backtest_progresses_stage(self):
        _, st = self.call("POST", "/api/v1/strategies", {"name": "btc-dca-2", "kind": "dca"}, tok=self.trader)
        status, updated = self.call("PUT", "/api/v1/strategies/%d/params" % st["id"], {"params": {"daily_minor": 250, "days": 30}}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertEqual(updated["params"]["daily_minor"], 250)
        status, bt = self.call("POST", "/api/v1/strategies/%d/backtest" % st["id"], {}, tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertTrue(bt["simulated"])
        self.assertEqual(bt["invested_minor"], 7500)
        self.assertIn("max_drawdown_pct", bt)
        _, after = self.call("GET", "/api/v1/strategies/%d" % st["id"], tok=self.viewer)
        backtest_stage = next(s for s in after["stages"] if s["stage"] == "backtest")
        self.assertEqual(backtest_stage["completed"], 1)
        self.assertEqual(after["status"], "backtested")
        _, runs = self.call("GET", "/api/v1/backtests", tok=self.viewer)
        self.assertTrue(any(r["strategy_id"] == st["id"] for r in runs["backtests"]))
        self.assertEqual(self.call("POST", "/api/v1/backtests/dca", {"symbol": "BTC", "daily_minor": 0, "days": 10}, tok=self.viewer)[0], 422)

    def test_only_admin_changes_stages_and_approval_requires_all(self):
        _, st = self.call("POST", "/api/v1/strategies", {"name": "grid-1", "kind": "grid"}, tok=self.trader)
        stages = ["research", "backtest", "walk_forward", "out_of_sample", "paper", "risk_validation", "approved"]
        self.assertEqual(self.call("POST", "/api/v1/strategies/%d/stages" % st["id"], {"stage": "research", "completed": True}, tok=self.trader)[0], 403)
        for s in stages[:-1]:
            status, cur = self.call("POST", "/api/v1/strategies/%d/stages" % st["id"], {"stage": s, "completed": True}, tok=self.admin)
            self.assertEqual(status, 200)
            self.assertFalse(cur["promotion_complete"])
        status, cur = self.call("POST", "/api/v1/strategies/%d/stages" % st["id"], {"stage": "approved", "completed": True}, tok=self.admin)
        self.assertTrue(cur["promotion_complete"])
        self.assertEqual(cur["status"], "approved")


class TestReportsAndFrontend(ApiTestCase):
    def test_balance_sheet_equation_after_trade(self):
        self.order(client_order_id="bs-1")
        status, bs = self.call("GET", "/api/v1/reports/balance-sheet", tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertTrue(bs["balanced"])
        gbp = next(c for c in bs["currencies"] if c["currency"] == "GBP")
        self.assertEqual(gbp["assets_minor"], gbp["liabilities_plus_equity_minor"])
        self.assertLess(gbp["expense_minor"], 0 + 1) if False else None
        self.assertGreater(gbp["expense_minor"], 0)  # fee expensed

    def test_frontend_assets_served_with_csp(self):
        for path, needle in (("/", b"Financial System Build"), ("/static/app.js", b"/api/v1/reconciliation"),
                             ("/static/styles.css", b".card")):
            status, headers, body = self.app.handle("GET", path, {}, b"")
            self.assertEqual(status, 200, path)
            self.assertIn(needle, body)
            self.assertIn("Content-Security-Policy", headers)
        status, headers, body = self.app.handle("GET", "/static/../api.py", {}, b"")
        self.assertEqual(status, 404)
        status, headers, body = self.app.handle("GET", "/static/missing.js", {}, b"")
        self.assertEqual(status, 404)


class TestHttpFullStack(unittest.TestCase):
    """One real-socket end-to-end journey over HTTP: login → ledger → order → reconcile → audit."""

    def test_end_to_end_http_journey(self):
        import tempfile
        tmp = tempfile.mkdtemp(prefix="fs-e2e-")
        db = os.path.join(tmp, "fs.db")
        from financial_system.api import create_admin
        create_admin(db, "admin@e2e.test", "admin-pass-123")
        server = make_server(db, host="127.0.0.1", port=0)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=8)

        def req(method, path, body=None, token=None):
            headers = {"Content-Type": "application/json"}
            if token:
                headers["Authorization"] = "Bearer " + token
            conn.request(method, path, json.dumps(body) if body is not None else None, headers)
            res = conn.getresponse()
            return res.status, json.loads(res.read() or b"{}")

        try:
            conn.request("GET", "/")
            page = conn.getresponse()
            html = page.read().decode()
            self.assertEqual(page.status, 200)
            self.assertIn("/static/app.js", html)
            self.assertIn("data-tab=\"strategies\"", html)
            status, login = req("POST", "/api/v1/auth/login", {"email": "admin@e2e.test", "password": "admin-pass-123"})
            self.assertEqual(status, 200)
            tok = login["token"]
            status, entry = req("POST", "/api/v1/journal-entries", {
                "ref": "e2e-open", "description": "opening",
                "lines": [{"account_code": "1000", "direction": "debit", "amount_minor": 50000},
                          {"account_code": "2000", "direction": "credit", "amount_minor": 50000}]}, tok)
            self.assertEqual(status, 200)
            status, order = req("POST", "/api/v1/orders", {"client_order_id": "e2e-1", "symbol": "ETH", "side": "buy", "qty": 0.05, "mode": "paper"}, tok)
            self.assertEqual(status, 200)
            self.assertIn(order["status"], ("filled", "risk_rejected"))
            status, rec = req("POST", "/api/v1/reconciliation", {"statement_ref": "e2e-stmt", "lines": [
                {"ref": "e2e-open", "direction": "inflow", "amount_minor": 50000}]}, tok)
            self.assertEqual(status, 200)
            self.assertFalse(rec["reconciled"])  # order-fill cash movement is not on the statement
            self.assertIn("e2e-open", [m["ref"] for m in rec["matched"]])
            self.assertTrue(any(m["ref"].startswith("order-") for m in rec["missing_external"]))
            status, verify = req("GET", "/api/v1/audit/verify", token=tok)
            self.assertEqual(status, 200)
            self.assertTrue(verify["valid"])
            status, strat = req("POST", "/api/v1/strategies", {"name": "e2e-strat", "kind": "dca"}, tok)
            self.assertEqual(status, 200)
            status, bt = req("POST", "/api/v1/strategies/%d/backtest" % strat["id"], {}, tok)
            self.assertEqual(status, 200)
            self.assertTrue(bt["simulated"])
        finally:
            conn.close()
            server.shutdown()
            server.server_close()
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
