"""Full-stack tests for the Financial System Build slice (HTTP API + SQLite + dashboard)."""

import http.client
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from financial_system.api import App, create_admin, make_server  # noqa: E402
from financial_system.store_audit import verify_audit_chain  # noqa: E402

ADMIN = ("admin@test.local", "admin-pass-123")
TRADER = ("trader@test.local", "trader-pass-123")
VIEWER = ("viewer@test.local", "viewer-pass-123")


class ApiTestCase(unittest.TestCase):
    def setUp(self):
        import uuid
        self.ip = "10.%d.%d.%d" % ((id(self) >> 8) % 250, (id(self) >> 4) % 250, id(self) % 250)
        self.tmp = tempfile.mkdtemp(prefix="fs-test-")
        self.db = os.path.join(self.tmp, "financial.db")
        self.app = App(self.db)
        create_admin(self.db, *ADMIN)
        self.add_user(TRADER, "trader")
        self.add_user(VIEWER, "viewer")
        self.admin = self.login(*ADMIN)
        self.trader = self.login(*TRADER)
        self.viewer = self.login(*VIEWER)
        # opening capital: 1,000 GBP from client deposits
        self.call("POST", "/api/v1/journal-entries", tok=self.admin, body={
            "ref": "opening-1", "description": "Opening client deposit",
            "lines": [
                {"account_code": "1000", "direction": "debit", "amount_minor": 100000},
                {"account_code": "2000", "direction": "credit", "amount_minor": 100000},
            ]})

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def add_user(self, creds, role):
        from financial_system.auth import create_user
        from financial_system.db import connect
        conn = connect(self.db)
        try:
            create_user(conn, creds[0], creds[1], role)
        finally:
            conn.close()

    def call(self, method, path, body=None, tok=None, raw=False, remote=None):
        headers = {"Authorization": "Bearer " + tok} if tok else {}
        payload = json.dumps(body).encode() if body is not None else b""
        status, _hdrs, data = self.app.handle(method, path, headers, payload, remote=remote or self.ip)
        if raw:
            return status, data
        return status, json.loads(data)

    def login(self, email, password):
        status, data = self.call("POST", "/api/v1/auth/login", {"email": email, "password": password})
        self.assertEqual(status, 200, data)
        return data["token"]

    def order(self, tok=None, **kw):
        payload = {"client_order_id": kw.pop("client_order_id", None) or "ord-%d" % id(kw),
                   "symbol": "BTC", "side": "buy", "qty": 0.001, "mode": "paper"}
        payload.update(kw)
        return self.call("POST", "/api/v1/orders", payload, tok=tok or self.trader)


class TestHealthAndAuth(ApiTestCase):
    def test_health_is_public_and_honest(self):
        status, data = self.call("GET", "/api/v1/health")
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["mode"], "paper")
        self.assertFalse(data["live_enabled"])
        self.assertEqual(data["live_adapter"], "not-connected")
        self.assertTrue(data["simulated_data"])

    def test_unauthenticated_requests_rejected(self):
        for path in ("/api/v1/accounts", "/api/v1/portfolio", "/api/v1/risk/status", "/api/v1/orders"):
            status, _ = self.call("GET", path)
            self.assertEqual(status, 401, path)

    def test_bad_password_rejected(self):
        status, data = self.call("POST", "/api/v1/auth/login", {"email": ADMIN[0], "password": "wrong-password"})
        self.assertEqual(status, 401)
        self.assertEqual(data["error"]["code"], "invalid_credentials")

    def test_logout_revokes_token(self):
        tok = self.login(*VIEWER)
        self.assertEqual(self.call("GET", "/api/v1/me", tok=tok)[0], 200)
        self.assertEqual(self.call("POST", "/api/v1/auth/logout", {}, tok=tok)[0], 200)
        self.assertEqual(self.call("GET", "/api/v1/me", tok=tok)[0], 401)

    def test_role_enforcement(self):
        body = {"ref": "v1", "description": "viewer attempt", "lines": [
            {"account_code": "1000", "direction": "debit", "amount_minor": 1},
            {"account_code": "2000", "direction": "credit", "amount_minor": 1}]}
        self.assertEqual(self.call("POST", "/api/v1/journal-entries", body, tok=self.viewer)[0], 403)
        self.assertEqual(self.call("POST", "/api/v1/journal-entries", body, tok=self.trader)[0], 200)
        self.assertEqual(self.order(tok=self.viewer)[0], 403)
        self.assertEqual(self.call("PUT", "/api/v1/risk/limits",
                                   {"scope": "global", "key": "max_open_orders", "value_minor": 5},
                                   tok=self.trader)[0], 403)

    def test_password_and_token_not_stored_in_clear(self):
        from financial_system.db import connect
        conn = connect(self.db)
        try:
            user = conn.execute("SELECT * FROM users WHERE email = ?", (ADMIN[0],)).fetchone()
            self.assertNotEqual(user["password_hash"], ADMIN[1])
            self.assertEqual(len(user["password_hash"]), 64)
            sess = conn.execute("SELECT * FROM sessions LIMIT 1").fetchone()
            self.assertNotEqual(sess["token_hash"], self.admin)
            self.assertEqual(len(sess["token_hash"]), 64)
        finally:
            conn.close()


class TestLedger(ApiTestCase):
    def test_balanced_entry_posts_and_trial_balance_matches(self):
        status, entry = self.call("POST", "/api/v1/journal-entries", tok=self.trader, body={
            "ref": "funding-2", "description": "Second deposit",
            "lines": [
                {"account_code": "1000", "direction": "debit", "amount_minor": 5000},
                {"account_code": "2000", "direction": "credit", "amount_minor": 5000},
            ]})
        self.assertEqual(status, 200)
        self.assertEqual(entry["status"], "posted")
        self.assertEqual(len(entry["postings"]), 2)
        status, trial = self.call("GET", "/api/v1/reports/trial-balance", tok=self.viewer)
        self.assertTrue(trial["balanced"])
        gbp = next(c for c in trial["currencies"] if c["currency"] == "GBP")
        self.assertEqual(gbp["debits"], gbp["credits"])

    def test_unbalanced_entry_rejected(self):
        status, data = self.call("POST", "/api/v1/journal-entries", tok=self.trader, body={
            "ref": "bad-1", "description": "Unbalanced",
            "lines": [
                {"account_code": "1000", "direction": "debit", "amount_minor": 5000},
                {"account_code": "2000", "direction": "credit", "amount_minor": 4000},
            ]})
        self.assertEqual(status, 422)
        self.assertEqual(data["error"]["code"], "unbalanced_entry")

    def test_single_posting_rejected(self):
        status, data = self.call("POST", "/api/v1/journal-entries", tok=self.trader, body={
            "ref": "one-line", "description": "x",
            "lines": [{"account_code": "1000", "direction": "debit", "amount_minor": 5}]})
        self.assertEqual(status, 422)

    def test_non_positive_or_non_integer_amount_rejected(self):
        for amount in (0, -5, 1.5, "10"):
            status, _ = self.call("POST", "/api/v1/journal-entries", tok=self.trader, body={
                "ref": "amt-%s" % amount, "description": "x",
                "lines": [
                    {"account_code": "1000", "direction": "debit", "amount_minor": amount},
                    {"account_code": "2000", "direction": "credit", "amount_minor": amount},
                ]})
            self.assertEqual(status, 422, amount)

    def test_idempotent_replay_returns_same_entry(self):
        body = {"ref": "idem-1", "description": "Replay me", "lines": [
            {"account_code": "1000", "direction": "debit", "amount_minor": 2500},
            {"account_code": "2000", "direction": "credit", "amount_minor": 2500}]}
        s1, e1 = self.call("POST", "/api/v1/journal-entries", body, tok=self.trader)
        s2, e2 = self.call("POST", "/api/v1/journal-entries", body, tok=self.trader)
        self.assertEqual((s1, s2), (200, 200))
        self.assertEqual(e1["id"], e2["id"])
        status, entries = self.call("GET", "/api/v1/journal-entries", tok=self.viewer)
        self.assertEqual(len([e for e in entries["entries"] if e["ref"] == "idem-1"]), 1)

    def test_reference_conflict_on_different_payload(self):
        body = {"ref": "conflict-1", "description": "First", "lines": [
            {"account_code": "1000", "direction": "debit", "amount_minor": 100},
            {"account_code": "2000", "direction": "credit", "amount_minor": 100}]}
        self.assertEqual(self.call("POST", "/api/v1/journal-entries", body, tok=self.trader)[0], 200)
        body["lines"][0]["amount_minor"] = 200
        body["lines"][1]["amount_minor"] = 200
        status, data = self.call("POST", "/api/v1/journal-entries", body, tok=self.trader)
        self.assertEqual(status, 409)
        self.assertEqual(data["error"]["code"], "reference_conflict")

    def test_multi_currency_entry_balances_per_currency(self):
        body = {"ref": "btc-1", "description": "BTC deposit", "lines": [
            {"account_code": "1200", "direction": "debit", "amount_minor": 1000000},
            {"account_code": "3100", "direction": "credit", "amount_minor": 1000000}]}
        self.assertEqual(self.call("POST", "/api/v1/journal-entries", body, tok=self.admin)[0], 200)
        bad = {"ref": "btc-bad", "description": "Cross-currency unbalanced", "lines": [
            {"account_code": "1200", "direction": "debit", "amount_minor": 100},
            {"account_code": "1000", "direction": "credit", "amount_minor": 100}]}
        self.assertEqual(self.call("POST", "/api/v1/journal-entries", bad, tok=self.admin)[0], 422)
        _, trial = self.call("GET", "/api/v1/reports/trial-balance", tok=self.viewer)
        btc = next(c for c in trial["currencies"] if c["currency"] == "BTC")
        self.assertTrue(btc["balanced"])

    def test_reversal_is_linked_and_only_once(self):
        status, entry = self.call("POST", "/api/v1/journal-entries", tok=self.trader, body={
            "ref": "rev-src", "description": "Mistake",
            "lines": [
                {"account_code": "1000", "direction": "debit", "amount_minor": 700},
                {"account_code": "2000", "direction": "credit", "amount_minor": 700}]})
        self.assertEqual(status, 200)
        status, rev = self.call("POST", "/api/v1/journal-entries/%d/reverse" % entry["id"],
                                {"ref": "rev-1", "reason": "duplicate"}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertEqual(rev["reverses_id"], entry["id"])
        self.assertEqual(rev["postings"][0]["direction"], "credit")
        status, orig = self.call("GET", "/api/v1/journal-entries/%d" % entry["id"], tok=self.viewer)
        self.assertEqual(orig["status"], "reversed")
        again, data = self.call("POST", "/api/v1/journal-entries/%d/reverse" % entry["id"],
                                {"ref": "rev-2", "reason": "again"}, tok=self.trader)
        self.assertEqual(again, 409)
        self.assertEqual(data["error"]["code"], "already_reversed")

    def test_account_balances_reflect_postings(self):
        _, accts = self.call("GET", "/api/v1/accounts", tok=self.viewer)
        cash = next(a for a in accts["accounts"] if a["code"] == "1000")
        self.assertEqual(cash["balance_minor"], 100000)
        liab = next(a for a in accts["accounts"] if a["code"] == "2000")
        self.assertEqual(liab["balance_minor"], 100000)


class TestTradingRiskPolicy(ApiTestCase):
    def test_paper_market_buy_fills_and_posts_balanced_ledger(self):
        status, order = self.order(client_order_id="buy-1")
        self.assertEqual(status, 200)
        self.assertEqual(order["status"], "filled")
        self.assertGreater(order["filled_qty"], 0)
        self.assertEqual(order["fee_minor"], max(1, int(round(order["filled_price_minor"] * 0.001 * 10 / 10000))))
        _, trial = self.call("GET", "/api/v1/reports/trial-balance", tok=self.viewer)
        self.assertTrue(trial["balanced"])
        _, portfolio = self.call("GET", "/api/v1/portfolio", tok=self.viewer)
        self.assertEqual(len(portfolio["positions"]), 1)
        self.assertEqual(portfolio["positions"][0]["symbol"], "BTC")
        self.assertEqual(portfolio["valuation"], "simulated")

    def test_order_idempotency(self):
        s1, o1 = self.order(client_order_id="same-key")
        s2, o2 = self.order(client_order_id="same-key")
        self.assertEqual((s1, s2), (200, 200))
        self.assertEqual(o1["id"], o2["id"])
        _, orders = self.call("GET", "/api/v1/orders", tok=self.viewer)
        self.assertEqual(len([o for o in orders["orders"] if o["client_order_id"] == "same-key"]), 1)

    def test_risk_engine_rejects_oversized_order(self):
        status, order = self.order(client_order_id="too-big", qty=0.05)  # ~£1,280 > £500 limit
        self.assertEqual(status, 200)
        self.assertEqual(order["status"], "risk_rejected")
        self.assertIn("max_order_notional_exceeded", order["reason"])

    def test_risk_engine_rejects_insufficient_cash_and_reserve(self):
        _, order = self.order(client_order_id="no-cash", symbol="SPY", qty=3.0)  # notional > limits/cash
        self.assertEqual(order["status"], "risk_rejected")
        self.assertTrue(order["reason"].startswith("risk:"))

    def test_sell_without_position_rejected(self):
        _, order = self.order(client_order_id="sell-none", side="sell", qty=0.001)
        self.assertEqual(order["status"], "risk_rejected")
        self.assertIn("insufficient_position", order["reason"])

    def test_limit_order_rests_when_not_marketable_and_can_cancel(self):
        _, ticker = self.call("GET", "/api/v1/prices/BTC", tok=self.viewer)
        _, order = self.order(client_order_id="limit-rest", order_type="limit",
                              limit_price_minor=max(1, ticker["price_minor"] // 2), qty=0.001)
        self.assertEqual(order["status"], "accepted")  # sits open below market
        status, cancelled = self.call("POST", "/api/v1/orders/%d/cancel" % order["id"], {}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertEqual(cancelled["status"], "cancelled")
        again, _ = self.call("POST", "/api/v1/orders/%d/cancel" % order["id"], {}, tok=self.trader)
        self.assertEqual(again, 409)

    def test_research_mode_cannot_place_orders(self):
        _, order = self.order(client_order_id="research-1", mode="research")
        self.assertEqual(order["status"], "policy_rejected")
        self.assertIn("research_mode_cannot_place_orders", order["reason"])

    def test_live_order_rejected_while_live_disabled(self):
        _, order = self.order(client_order_id="live-1", mode="live")
        self.assertEqual(order["status"], "policy_rejected")
        self.assertIn("live_mode_disabled", order["reason"])
        self.assertIn("promotion_gates_incomplete", order["reason"])

    def test_ai_proposed_live_order_requires_human_approval_ref(self):
        # even if an admin force-enabled live state directly, policy must reject an AI order without approval
        from financial_system.db import connect
        conn = connect(self.db)
        conn.execute("UPDATE system_state SET value='true' WHERE key='live_enabled'")
        conn.execute("UPDATE promotion_gates SET completed=1")
        conn.close()
        _, order = self.order(client_order_id="ai-live-1", mode="live", proposed_by="ai")
        self.assertEqual(order["status"], "policy_rejected")
        self.assertIn("ai_live_requires_human_approval_ref", order["reason"])

    def test_ai_proposal_in_paper_mode_is_allowed_through_gates(self):
        _, order = self.order(client_order_id="ai-paper-1", mode="paper", proposed_by="ai")
        self.assertEqual(order["status"], "filled")

    def test_emergency_stop_blocks_orders_and_preserves_history(self):
        _, first = self.order(client_order_id="pre-stop")
        self.assertEqual(first["status"], "filled")
        _, before = self.call("GET", "/api/v1/orders", tok=self.viewer)
        _, audit_before = self.call("GET", "/api/v1/audit", tok=self.viewer)
        status, state = self.call("POST", "/api/v1/system/emergency-stop",
                                  {"active": True, "reason": "test halt"}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertTrue(state["emergency_stop"])
        _, blocked = self.order(client_order_id="post-stop")
        self.assertEqual(blocked["status"], "risk_rejected")
        self.assertIn("emergency_stop_active", blocked["reason"])
        _, after = self.call("GET", "/api/v1/orders", tok=self.viewer)
        self.assertEqual(len(after["orders"]), len(before["orders"]) + 1)
        self.assertEqual(after["orders"][1]["status"], "filled")
        _, audit_after = self.call("GET", "/api/v1/audit", tok=self.viewer)
        self.assertGreater(len(audit_after["audit"]), len(audit_before["audit"]))
        # trader cannot release the stop
        denied, _ = self.call("POST", "/api/v1/system/emergency-stop", {"active": False}, tok=self.trader)
        self.assertEqual(denied, 403)
        ok, state2 = self.call("POST", "/api/v1/system/emergency-stop", {"active": False}, tok=self.admin)
        self.assertEqual(ok, 200)
        self.assertFalse(state2["emergency_stop"])

    def test_ai_cannot_change_risk_limits(self):
        status, data = self.call("PUT", "/api/v1/risk/limits",
                                 {"scope": "global", "key": "max_order_notional_minor",
                                  "value_minor": 1, "proposed_by": "ai"}, tok=self.admin)
        self.assertEqual(status, 403)
        self.assertEqual(data["error"]["code"], "ai_cannot_change_limits")

    def test_admin_limit_change_is_audited_with_previous_and_new(self):
        status, data = self.call("PUT", "/api/v1/risk/limits",
                                 {"scope": "global", "key": "max_open_orders", "value_minor": 7}, tok=self.admin)
        self.assertEqual(status, 200)
        self.assertEqual(data["previous"], 20)
        self.assertEqual(data["value_minor"], 7)
        _, audit = self.call("GET", "/api/v1/audit?limit=5", tok=self.viewer)
        last = audit["audit"][0]
        self.assertEqual(last["action"], "risk.limit_changed")
        detail = json.loads(last["detail"])
        self.assertEqual((detail["previous"], detail["new"]), (20, 7))


class TestGovernance(ApiTestCase):
    def _complete_all_gates(self):
        stages = ["research", "backtest", "walk_forward", "out_of_sample", "paper", "risk_validation", "approved"]
        for st in stages:
            status, state = self.call("POST", "/api/v1/system/promotion", {"stage": st, "completed": True}, tok=self.admin)
            self.assertEqual(status, 200, state)
        return state

    def test_live_mode_disabled_by_default_and_requires_admin(self):
        _, state = self.call("GET", "/api/v1/system/state", tok=self.viewer)
        self.assertFalse(state["live_enabled"])
        self.assertTrue(state["live_confirm_phrase_required"])
        status, _ = self.call("POST", "/api/v1/system/live-mode", {"enable": True, "confirm": "ENABLE LIVE"}, tok=self.trader)
        self.assertEqual(status, 403)

    def test_live_enable_fails_with_incomplete_gates(self):
        status, data = self.call("POST", "/api/v1/system/live-mode",
                                 {"enable": True, "confirm": "ENABLE LIVE"}, tok=self.admin)
        self.assertEqual(status, 409)
        self.assertEqual(data["error"]["code"], "promotion_gates_incomplete")

    def test_live_enable_requires_exact_confirmation(self):
        self._complete_all_gates()
        status, data = self.call("POST", "/api/v1/system/live-mode",
                                 {"enable": True, "confirm": "yes"}, tok=self.admin)
        self.assertEqual(status, 422)
        self.assertEqual(data["error"]["code"], "confirmation_required")
        status, state = self.call("POST", "/api/v1/system/live-mode",
                                  {"enable": True, "confirm": "ENABLE LIVE"}, tok=self.admin)
        self.assertEqual(status, 200)
        self.assertTrue(state["live_enabled"])
        # live order is now allowed through the gates but honestly refused: no adapter connected
        _, order = self.order(client_order_id="live-2", mode="live")
        self.assertEqual(order["status"], "rejected")
        self.assertIn("live_not_connected", order["reason"])
        # re-opening a promotion stage automatically disables live mode
        _, state = self.call("POST", "/api/v1/system/promotion", {"stage": "paper", "completed": False}, tok=self.admin)
        self.assertFalse(state["live_enabled"])

    def test_mode_change_requires_admin_and_live_flag(self):
        status, _ = self.call("POST", "/api/v1/system/mode", {"mode": "research"}, tok=self.trader)
        self.assertEqual(status, 403)
        status, state = self.call("POST", "/api/v1/system/mode", {"mode": "research"}, tok=self.admin)
        self.assertEqual(status, 200)
        self.assertEqual(state["mode"], "research")
        status, data = self.call("POST", "/api/v1/system/mode", {"mode": "live"}, tok=self.admin)
        self.assertEqual(status, 409)
        self.assertEqual(data["error"]["code"], "live_mode_disabled")

    def test_terms_require_disclosure_acknowledgement(self):
        status, _ = self.call("POST", "/api/v1/system/terms", {"version": "2026.1", "disclosures_acknowledged": False}, tok=self.admin)
        self.assertEqual(status, 422)
        status, state = self.call("POST", "/api/v1/system/terms", {"version": "2026.1", "disclosures_acknowledged": True}, tok=self.admin)
        self.assertEqual(status, 200)
        self.assertEqual(state["terms_version"], "2026.1")


class TestAuditYieldSimulation(ApiTestCase):
    def test_audit_chain_valid_and_tamper_evident(self):
        self.order(client_order_id="audit-1")
        _, verify = self.call("GET", "/api/v1/audit/verify", tok=self.viewer)
        self.assertTrue(verify["valid"])
        self.assertGreater(verify["records_checked"], 5)
        from financial_system.db import connect
        conn = connect(self.db)
        conn.execute("UPDATE audit_log SET detail = '{\"tampered\":true}' WHERE id = 3")
        valid, checked, bad = verify_audit_chain(conn)
        conn.close()
        self.assertFalse(valid)
        self.assertEqual(bad, 3)

    def test_yield_projection_is_labelled_simulated_and_compounds(self):
        _, p = self.call("POST", "/api/v1/yield/projection", {
            "principal_minor": 100000, "annual_rate_pct": 5, "years": 1,
            "compounding": "annual", "monthly_contribution_minor": 0}, tok=self.viewer)
        self.assertTrue(p["simulated"])
        self.assertFalse(p["guaranteed"])
        self.assertEqual(p["future_value_minor"], 105000)
        _, monthly = self.call("POST", "/api/v1/yield/projection", {
            "principal_minor": 100000, "annual_rate_pct": 5, "years": 1,
            "compounding": "monthly", "monthly_contribution_minor": 0}, tok=self.viewer)
        self.assertGreater(monthly["future_value_minor"], p["future_value_minor"])
        _, contrib = self.call("POST", "/api/v1/yield/projection", {
            "principal_minor": 0, "annual_rate_pct": 0, "years": 1,
            "compounding": "monthly", "monthly_contribution_minor": 1000}, tok=self.viewer)
        self.assertEqual(contrib["future_value_minor"], 12000)

    def test_backtest_is_simulated_with_metrics(self):
        _, bt = self.call("POST", "/api/v1/backtests/dca", {"symbol": "BTC", "daily_minor": 100, "days": 30}, tok=self.viewer)
        self.assertTrue(bt["simulated"])
        self.assertEqual(bt["price_source"], "simulated")
        self.assertEqual(bt["invested_minor"], 3000)
        for key in ("total_return_pct", "max_drawdown_pct", "fees_minor", "final_value_minor"):
            self.assertIn(key, bt)


class TestHttpServerAndDashboard(ApiTestCase):
    def test_real_http_server_and_static_dashboard(self):
        server = make_server(self.db, host="127.0.0.1", port=0)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            conn.request("GET", "/")
            res = conn.getresponse()
            body = res.read().decode()
            self.assertEqual(res.status, 200)
            self.assertIn("Financial System Build", body)
            self.assertIn("emergency stop", body.lower())
            conn.request("GET", "/api/v1/health")
            res = conn.getresponse()
            data = json.loads(res.read())
            self.assertEqual(data["status"], "ok")
            # login and authenticated call over real HTTP
            conn.request("POST", "/api/v1/auth/login", json.dumps({"email": ADMIN[0], "password": ADMIN[1]}),
                         {"Content-Type": "application/json"})
            res = conn.getresponse()
            token = json.loads(res.read())["token"]
            conn.request("GET", "/api/v1/system/state", headers={"Authorization": "Bearer " + token})
            res = conn.getresponse()
            self.assertEqual(res.status, 200)
            conn.close()
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
