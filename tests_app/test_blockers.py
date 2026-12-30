"""Tests for blocker-removal pass (v5.1): trailing stops, modify, pending/chain ledger,
rules, text import/export, statement import, CGT, PDF, notifications/webhooks,
vault, providers, DeFi, FIX/ISO, optimisers, curve, option chain, FIRE MC,
sentiment, anomaly, walk-forward, market-making, prometheus, websocket."""
import base64
import hashlib
import hmac
import http.client
import json
import os
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from test_financial_system import ADMIN, TRADER, VIEWER, ApiTestCase  # noqa: E402

from financial_system import analytics2, messaging  # noqa: E402
from financial_system.db import connect  # noqa: E402


class _Stub(BaseHTTPRequestHandler):
    recv = []
    def log_message(self, *a): return
    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        if self.path.startswith("/api/v3/ticker/price"):
            return self._send(200, {"symbol": "BTCUSDT", "price": "25000.50"})
        if self.path.startswith("/api/v3/depth"):
            return self._send(200, {"bids": [["24999.00", "1.0"], ["24998.00", "2.0"]], "asks": [["25001.00", "1.0"], ["25002.00", "2.0"]]})
        if self.path.startswith("/api/v3/klines"):
            base = 1700000000000
            return self._send(200, [[base + i * 86400000, "1", "1", "1", str(100 + i), "1"] for i in range(10)])
        return self._send(404, {"error": "not found"})
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n)
        type(self).recv.append({"path": self.path, "body": raw, "headers": dict(self.headers)})
        if self.path == "/webhook":
            return self._send(200, {"ok": True})
        if self.path.startswith("/rpc"):
            req = json.loads(raw)
            if req.get("method") == "eth_getBalance":
                return self._send(200, {"jsonrpc": "2.0", "id": 1, "result": "0xde0b6b3a7640000"})
            if req.get("method") == "eth_call":
                return self._send(200, {"jsonrpc": "2.0", "id": 1, "result": "0x" + hex(1500000)[2:]})
            return self._send(200, {"jsonrpc": "2.0", "id": 1, "error": {"message": "unsupported"}})
        if self.path.endswith("/sendMessage"):
            return self._send(200, {"ok": True, "result": {"message_id": 1}})
        return self._send(200, {"ok": True})


class BugBase(ApiTestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), _Stub)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = "http://127.0.0.1:%d" % cls.port

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close()

    def setUp(self):
        super().setUp()
        os.environ["FIN_MASTER_KEY"] = base64.b64encode(b"k" * 32).decode()
        _Stub.recv.clear()


class TestOrdersV51(BugBase):
    def test_trailing_stop_ratchets_and_triggers(self):
        self.order(client_order_id="tr-buy", qty=0.002)
        _, o = self.call("POST", "/api/v1/orders", {"client_order_id": "tr-1", "symbol": "BTC", "side": "sell",
                                                    "qty": 0.001, "order_type": "trailing_stop", "trailing_pct": 5, "mode": "paper"}, tok=self.trader)
        self.assertEqual(o["status"], "accepted")
        _, ticker = self.call("GET", "/api/v1/prices/BTC", tok=self.viewer)
        # raise the trailing extreme above current price, then drop price below extreme*(1-5%)
        conn = connect(self.db)
        conn.execute("UPDATE orders SET trail_extreme_minor = ? WHERE id = ?", (int(ticker["price_minor"] * 1.20), o["id"]))
        conn.close()
        _, ev = self.call("POST", "/api/v1/orders/evaluate-triggers", {}, tok=self.trader)
        self.assertEqual(ev["results"][0]["action"], "filled")
        _, o2 = self.call("GET", "/api/v1/orders/%d" % o["id"], tok=self.viewer)
        self.assertEqual(o2["status"], "filled")

    def test_trailing_stop_validation(self):
        _, r = self.call("POST", "/api/v1/orders", {"client_order_id": "tr-bad", "symbol": "BTC", "side": "sell", "qty": 1, "order_type": "trailing_stop", "trailing_pct": 99, "mode": "paper"}, tok=self.trader)
        self.assertEqual(r["error"]["code"], "invalid_trailing_pct")

    def test_modify_order_cancel_replace(self):
        _, ticker = self.call("GET", "/api/v1/prices/BTC", tok=self.viewer)
        _, o = self.call("POST", "/api/v1/orders", {"client_order_id": "mod-1", "symbol": "BTC", "side": "buy", "qty": 0.001,
                                                    "order_type": "limit", "limit_price_minor": 1, "mode": "paper"}, tok=self.trader)
        status, m = self.call("PUT", "/api/v1/orders/%d" % o["id"], {"limit_price_minor": 2, "qty": 0.0005, "time_in_force": "day"}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertEqual(m["limit_price_minor"], 2)
        self.assertEqual(m["qty"], 0.0005)
        self.assertEqual(m["time_in_force"], "day")
        self.assertTrue(m["expires_at"].endswith("23:59:59Z"))
        self.assertEqual(self.call("PUT", "/api/v1/orders/%d" % o["id"], {"qty": 0.0005}, tok=self.viewer)[0], 403)
        self.assertEqual(self.call("PUT", "/api/v1/orders/%d" % o["id"], {}, tok=self.trader)[0], 422)


class TestLedgerV51(BugBase):
    def test_pending_entry_commit_void_expire_and_balances_excluded(self):
        body = {"ref": "pend-1", "description": "pending invoice", "pending": True, "expires_at": "2099-01-01T00:00:00Z",
                "lines": [{"account_code": "1000", "direction": "debit", "amount_minor": 7777}, {"account_code": "2000", "direction": "credit", "amount_minor": 7777}]}
        _, e = self.call("POST", "/api/v1/journal-entries", body, tok=self.trader)
        self.assertEqual(e["status"], "pending")
        _, trial = self.call("GET", "/api/v1/reports/trial-balance", tok=self.viewer)
        gbp = next(c for c in trial["currencies"] if c["currency"] == "GBP")
        self.assertEqual(gbp["debits"], 100000)  # opening only, pending excluded
        _, c = self.call("POST", "/api/v1/journal-entries/%d/commit" % e["id"], {}, tok=self.trader)
        self.assertEqual(c["status"], "posted")
        _, trial = self.call("GET", "/api/v1/reports/trial-balance", tok=self.viewer)
        gbp = next(c for c in trial["currencies"] if c["currency"] == "GBP")
        self.assertEqual(gbp["debits"], 107777)
        # void path
        _, e2 = self.call("POST", "/api/v1/journal-entries", {"ref": "pend-2", "description": "void me", "pending": True,
                                                              "lines": body["lines"]}, tok=self.trader)
        _, v = self.call("POST", "/api/v1/journal-entries/%d/void" % e2["id"], {"reason": "cancelled"}, tok=self.trader)
        self.assertEqual(v["status"], "void")
        self.assertEqual(self.call("POST", "/api/v1/journal-entries/%d/commit" % e2["id"], {}, tok=self.trader)[0], 409)
        # expire path
        _, e3 = self.call("POST", "/api/v1/journal-entries", {"ref": "pend-3", "description": "expire me", "pending": True,
                                                              "expires_at": "2000-01-01T00:00:00Z", "lines": body["lines"]}, tok=self.trader)
        _, ex = self.call("POST", "/api/v1/ledger/pending/expire", {}, tok=self.trader)
        self.assertGreaterEqual(ex["expired"], 1)
        _, e3b = self.call("GET", "/api/v1/journal-entries/%d" % e3["id"], tok=self.viewer)
        self.assertEqual(e3b["status"], "void")

    def test_linked_chain_atomic_and_idempotent_guard(self):
        legs = [
            {"description": "leg 1", "lines": [{"account_code": "1000", "direction": "debit", "amount_minor": 500}, {"account_code": "2000", "direction": "credit", "amount_minor": 500}]},
            {"description": "leg 2", "lines": [{"account_code": "2000", "direction": "debit", "amount_minor": 500}, {"account_code": "3000", "direction": "credit", "amount_minor": 500}]},
        ]
        status, chain = self.call("POST", "/api/v1/ledger/chains", {"chain_id": "chain-1", "description": "transfer", "legs": legs}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertEqual(len(chain["entries"]), 2)
        self.assertEqual([e["chain_seq"] for e in chain["entries"]], [1, 2])
        _, got = self.call("GET", "/api/v1/ledger/chains/chain-1", tok=self.viewer)
        self.assertEqual(len(got["entries"]), 2)
        self.assertEqual(self.call("POST", "/api/v1/ledger/chains", {"chain_id": "chain-1", "legs": legs}, tok=self.trader)[0], 409)
        bad = [legs[0], {"description": "bad", "lines": [{"account_code": "1000", "direction": "debit", "amount_minor": 1}, {"account_code": "2000", "direction": "credit", "amount_minor": 2}]}]
        self.assertEqual(self.call("POST", "/api/v1/ledger/chains", {"chain_id": "chain-2", "legs": bad}, tok=self.trader)[0], 422)
        _, trial = self.call("GET", "/api/v1/reports/trial-balance", tok=self.viewer)
        self.assertTrue(trial["balanced"])

    def test_text_export_import_roundtrip_and_query(self):
        self.call("POST", "/api/v1/journal-entries", {"ref": "txt-1", "description": "salary", "lines": [
            {"account_code": "1000", "direction": "debit", "amount_minor": 1234},
            {"account_code": "2000", "direction": "credit", "amount_minor": 1234}]}, tok=self.trader)
        status, _, body = self.app.handle("GET", "/api/v1/ledger/export.txt", {"Authorization": "Bearer " + self.viewer}, b"", remote=self.ip)
        self.assertEqual(status, 200)
        text = body.decode()
        self.assertIn('entry "txt-1" "salary"', text)
        # import into a fresh DB through a second app
        import tempfile, shutil
        from financial_system.api import App, create_admin
        tmp = tempfile.mkdtemp()
        try:
            db2 = os.path.join(tmp, "b.db"); app2 = App(db2); create_admin(db2, *ADMIN)
            st, _, raw = app2.handle("POST", "/api/v1/auth/login", {}, json.dumps({"email": ADMIN[0], "password": ADMIN[1]}).encode(), remote="1.2.3.4")
            tok2 = json.loads(raw)["token"]
            st, _, raw = app2.handle("POST", "/api/v1/ledger/import-text", {"Authorization": "Bearer " + tok2}, json.dumps({"text": text}).encode(), remote="1.2.3.4")
            res = json.loads(raw)
            self.assertGreaterEqual(res["imported"], 1)
            self.assertGreaterEqual(res["skipped_existing"], 0)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        status, q = self.call("POST", "/api/v1/ledger/query", {"description_contains": "salary", "min_amount": 1000}, tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertTrue(any(e["ref"] == "txt-1" for e in q["entries"]))

    def test_ledger_rules_tag_entries(self):
        status, rule = self.call("POST", "/api/v1/ledger-rules", {"name": "salary rule", "field": "description", "op": "contains", "value": "salary", "tag": "income"}, tok=self.trader)
        self.assertEqual(status, 200)
        _, e = self.call("POST", "/api/v1/journal-entries", {"ref": "rule-1", "description": "monthly salary", "lines": [
            {"account_code": "1000", "direction": "debit", "amount_minor": 100}, {"account_code": "2000", "direction": "credit", "amount_minor": 100}]}, tok=self.trader)
        self.assertEqual(e["tags"], ["income"])
        _, ap = self.call("POST", "/api/v1/ledger-rules/apply", {}, tok=self.trader)
        self.assertIn("updated", ap)
        _, q = self.call("POST", "/api/v1/ledger/query", {"tag": "income"}, tok=self.viewer)
        self.assertTrue(any(x["ref"] == "rule-1" for x in q["entries"]))
        self.assertEqual(self.call("DELETE", "/api/v1/ledger-rules/%d" % rule["id"], None, tok=self.trader)[0], 200)
        _, rules = self.call("GET", "/api/v1/ledger-rules", tok=self.viewer)
        self.assertEqual(rules["rules"], [])

    def test_statement_import_csv_ofx_qif(self):
        csv_text = "date,amount,description\n2026-01-02,100.00,Coffee deposit\n2026-01-03,-40.00,Snack\n"
        status, r = self.call("POST", "/api/v1/ledger/import-statement", {"format": "auto", "content": csv_text, "post": True}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertEqual(r["format"], "csv"); self.assertEqual(r["parsed"], 2); self.assertEqual(r["posted"], 2)
        ofx = '<OFX><BANKTRANLIST><STMTTRN><TRNTYPE>CREDIT</TRNTYPE><DTPOSTED>20260105</DTPOSTED><TRNAMT>25.50</TRNAMT><NAME>Refund</NAME></STMTTRN></BANKTRANLIST></OFX>'
        _, r2 = self.call("POST", "/api/v1/ledger/import-statement", {"format": "ofx", "content": ofx}, tok=self.trader)
        self.assertEqual(r2["parsed"], 1); self.assertEqual(r2["posted"], 0)
        qif = "!Type:Bank\nD01/07/2026\nT-12.30\nPSnack\n^\nD01/08/2026\nT50.00\nPRefund\n^\n"
        _, r3 = self.call("POST", "/api/v1/ledger/import-statement", {"format": "qif", "content": qif}, tok=self.trader)
        self.assertEqual(r3["parsed"], 2)
        _, trial = self.call("GET", "/api/v1/reports/trial-balance", tok=self.viewer)
        self.assertTrue(trial["balanced"])
        self.assertEqual(self.call("POST", "/api/v1/ledger/import-statement", {"format": "csv", "content": ""}, tok=self.trader)[0], 422)


class TestReportsV51(BugBase):
    def test_cgt_report_same_day_and_pool(self):
        _, t = self.call("GET", "/api/v1/prices/BTC", tok=self.viewer)
        p = t["price_minor"]
        conn = connect(self.db)
        conn.execute("UPDATE orders SET status='filled', filled_qty=qty, filled_price_minor=?, fee_minor=0, filled_at='2026-05-01T10:00:00Z' WHERE client_order_id='cgt-buy'", (p,))
        conn.close()
        self.order(client_order_id="cgt-buy2", qty=0.001)
        _, o = self.call("POST", "/api/v1/orders", {"client_order_id": "cgt-sell", "symbol": "BTC", "side": "sell", "qty": 0.001, "mode": "paper"}, tok=self.trader)
        self.assertEqual(o["status"], "filled")
        status, rep = self.call("GET", "/api/v1/reports/cgt?tax_year=2026/27", tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertTrue(rep["disposals"])
        d = rep["disposals"][0]
        self.assertEqual(d["symbol"], "BTC")
        self.assertTrue(any(m["type"] in ("same_day", "bed_and_breakfast", "s104_pool") for m in d["matches"]))
        self.assertIn("NOT tax advice", rep["disclaimer"])
        self.assertEqual(self.call("GET", "/api/v1/reports/cgt?tax_year=bad", tok=self.viewer)[0], 422)

    def test_pdf_tearsheet(self):
        status, headers, body = self.app.handle("GET", "/api/v1/reports/tearsheet.pdf", {"Authorization": "Bearer " + self.viewer}, b"", remote=self.ip)
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Content-Type"), "application/pdf")
        self.assertTrue(body.startswith(b"%PDF-1.4"))
        self.assertIn(b"Tear Sheet", body)
        self.assertTrue(body.rstrip().endswith(b"%%EOF"))


class TestNotifyWebhooks(BugBase):
    def test_notifications(self):
        self.assertEqual(self.call("POST", "/api/v1/notifications/test", {"title": "hello"}, tok=self.viewer)[0], 403)
        status, n = self.call("POST", "/api/v1/notifications/test", {"title": "hello", "body": "world"}, tok=self.trader)
        self.assertEqual(status, 200)
        _, lst = self.call("GET", "/api/v1/notifications?unread=1", tok=self.trader)
        self.assertTrue(any(x["id"] == n["notification_id"] for x in lst["notifications"]))
        _, rd = self.call("POST", "/api/v1/notifications/read", {"id": n["notification_id"]}, tok=self.trader)
        self.assertEqual(rd["updated"], 1)
        _, lst2 = self.call("GET", "/api/v1/notifications?unread=1", tok=self.trader)
        self.assertFalse(any(x["id"] == n["notification_id"] for x in lst2["notifications"]))

    def test_signed_webhook_delivery(self):
        status, hook = self.call("POST", "/api/v1/webhooks", {"url": self.base + "/webhook", "events": "order.*"}, tok=self.trader)
        self.assertEqual(status, 200)
        secret = hook["secret"]
        self.call("POST", "/api/v1/webhooks/emit", {"event": "order.filled", "data": {"test": 1}}, tok=self.trader)
        self.call("POST", "/api/v1/webhooks/emit", {"event": "other.event", "data": {}}, tok=self.trader)
        status, res = self.call("POST", "/api/v1/webhooks/dispatch", {}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertEqual(res["delivered"], 1)
        self.assertEqual(res["failed"], 1)  # other.event had no matching subscriber
        calls = [c for c in _Stub.recv if c["path"] == "/webhook"]
        self.assertEqual(len(calls), 1)
        body = calls[0]["body"]
        sig = calls[0]["headers"].get("X-Financial-Signature") or calls[0]["headers"].get("x-financial-signature")
        expect = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        self.assertEqual(sig, expect)
        self.assertEqual(calls[0]["headers"].get("X-Financial-Event") or calls[0]["headers"].get("x-financial-event"), "order.filled")
        _, ob = self.call("GET", "/api/v1/webhooks/outbox", tok=self.viewer)
        self.assertEqual(len(ob["outbox"]), 2)
        self.assertEqual(self.call("DELETE", "/api/v1/webhooks/%d" % hook["id"], None, tok=self.trader)[0], 200)

    def test_email_and_telegram_channels(self):
        _, r = self.call("POST", "/api/v1/notify/email", {"to": "a@b.c", "subject": "s", "body": "b"}, tok=self.admin)
        self.assertFalse(r["sent"])  # SMTP_HOST not configured in tests
        os.environ["FIN_TELEGRAM_TOKEN"] = "T"; os.environ["FIN_TELEGRAM_CHAT_ID"] = "123"; os.environ["FIN_TELEGRAM_BASE_URL"] = self.base
        try:
            _, t = self.call("POST", "/api/v1/notify/telegram", {"text": "hello"}, tok=self.admin)
            self.assertTrue(t["sent"])
            self.assertTrue(any("sendMessage" in c["path"] for c in _Stub.recv))
        finally:
            for k in ("FIN_TELEGRAM_TOKEN", "FIN_TELEGRAM_CHAT_ID", "FIN_TELEGRAM_BASE_URL"):
                os.environ.pop(k, None)


class TestProvidersVaultDefi(BugBase):
    def test_market_provider_switch_and_ticker(self):
        self.assertEqual(self.call("PUT", "/api/v1/market/provider", {"provider": "binance_public", "base_url": self.base}, tok=self.trader)[0], 403)
        status, r = self.call("PUT", "/api/v1/market/provider", {"provider": "binance_public", "base_url": self.base}, tok=self.admin)
        self.assertEqual(status, 200)
        _, t = self.call("GET", "/api/v1/market/ticker/BTC", tok=self.viewer)
        self.assertEqual(t["price_minor"], 2500050)
        self.assertEqual(t["provider"], "binance_public")
        self.assertFalse(t["simulated"])
        _, ob = self.call("GET", "/api/v1/market/orderbook/BTC?depth=2", tok=self.viewer)
        self.assertEqual(ob["spread_minor"], 2500100 - 2499900)
        # switch back
        self.call("PUT", "/api/v1/market/provider", {"provider": "simulated"}, tok=self.admin)
        _, t2 = self.call("GET", "/api/v1/market/ticker/BTC", tok=self.viewer)
        self.assertEqual(t2["provider"], "simulated")

    def test_vault_store_rotate_and_tamper(self):
        status, k = self.call("PUT", "/api/v1/vault/keys/binance", {"api_key": "KEY1", "api_secret": "SEC1"}, tok=self.admin)
        self.assertEqual(status, 200)
        self.assertEqual(k["version"], 1)
        _, k2 = self.call("POST", "/api/v1/vault/keys/binance/rotate", {"api_key": "KEY2", "api_secret": "SEC2"}, tok=self.admin)
        self.assertEqual(k2["version"], 2)
        _, keys = self.call("GET", "/api/v1/vault/keys", tok=self.admin)
        self.assertEqual(len(keys["keys"]), 2)
        self.assertEqual([x["active"] for x in keys["keys"]], [False, True])
        self.assertNotIn("KEY2", json.dumps(keys))
        from financial_system import keyvault as kv
        conn = connect(self.db)
        val = kv.get_active_key(conn, "binance")
        self.assertEqual(val, "KEY2\nSEC2")
        conn.execute("UPDATE provider_keys SET ciphertext = 'AAAA' WHERE version = 2")
        try:
            with self.assertRaises(Exception) as ctx:
                kv.get_active_key(conn, "binance")
            self.assertEqual(getattr(ctx.exception, "code", ""), "vault_tampered")
        finally:
            conn.close()
        self.assertEqual(self.call("GET", "/api/v1/vault/keys", tok=self.trader)[0], 403)

    def test_binance_signed_adapter_against_stub(self):
        from financial_system.providers import BinanceSpotAdapter
        os.environ["FIN_BINANCE_API_KEY"] = "testkey"; os.environ["FIN_BINANCE_API_SECRET"] = "testsecret"
        try:
            a = BinanceSpotAdapter(None, base_url=self.base)
            rec = a.place_order({"symbol": "BTC", "side": "buy", "qty": 0.01})
            self.assertEqual(rec.get("ok"), True)
            call = [c for c in _Stub.recv if c["path"].startswith("/api/v3/order")][0]
            self.assertIn("signature=", call["path"])
            self.assertIn("x-mbx-apikey", {k.lower() for k in call["headers"]})
        finally:
            os.environ.pop("FIN_BINANCE_API_KEY", None); os.environ.pop("FIN_BINANCE_API_SECRET", None)

    def test_defi_readonly_balance(self):
        addr = "0x" + "1" * 40
        status, r = self.call("POST", "/api/v1/defi/balance", {"address": addr, "rpc_url": self.base + "/rpc/"}, tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertEqual(r["raw_wei"], str(10 ** 18))
        self.assertEqual(r["balance_eth"], 1.0)
        self.assertTrue(r["read_only"])
        _, tokr = self.call("POST", "/api/v1/defi/balance", {"address": addr, "rpc_url": self.base + "/rpc/", "token_contract": "0x" + "2" * 40}, tok=self.viewer)
        self.assertEqual(tokr["raw_wei"], "1500000")
        self.assertEqual(self.call("POST", "/api/v1/defi/balance", {"address": "0x12", "rpc_url": self.base + "/rpc/"}, tok=self.viewer)[0], 422)


class TestMessagingAnalyticsV51(BugBase):
    def test_fix_and_iso20022(self):
        status, r = self.call("POST", "/api/v1/messages/fix/order", {"symbol": "BTC", "side": "buy", "qty": 0.01, "order_type": "limit",
                                                                     "limit_price_minor": 2500000, "time_in_force": "day", "client_order_id": "FIX1"}, tok=self.viewer)
        self.assertEqual(status, 200)
        parsed = r["parsed"]
        self.assertEqual(parsed["35"], "D"); self.assertEqual(parsed["55"], "BTC"); self.assertEqual(parsed["40"], "2"); self.assertEqual(parsed["59"], "0")
        self.assertEqual(parsed["44"], "25000.00")
        start = r["fix"].index("8=FIX.4.4"); checksum_calc = sum(("8=FIX.4.4|9=" + parsed["9"] + "|").encode()) or 0
        self.assertTrue(parsed["9"].isdigit()); self.assertTrue(parsed["10"].isdigit() and len(parsed["10"]) == 3)
        _, so = self.order(client_order_id="fix-ord")
        _, er = self.call("POST", "/api/v1/messages/fix/exec-report", {"order_id": so["id"]}, tok=self.viewer)
        self.assertEqual(er["parsed"]["35"], "8"); self.assertEqual(er["parsed"]["39"], "2")
        status, headers, body = self.app.handle("POST", "/api/v1/messages/iso20022/pain001", {"Authorization": "Bearer " + self.viewer},
                                                json.dumps({"payments": [{"amount": 12.5, "iban": "GB00TEST123", "reference": "inv 1"}], "debtor_name": "ACME & Co"}).encode(), remote=self.ip)
        self.assertEqual(status, 200)
        xml = body.decode()
        self.assertIn("pain.001.001.09", xml); self.assertIn("<CtrlSum>12.50</CtrlSum>", xml); self.assertIn("ACME &amp; Co", xml)

    def test_optimisers_all_methods(self):
        for method in ("inverse_vol", "min_variance", "max_sharpe", "hrp"):
            status, r = self.call("GET", "/api/v1/analytics/optimize?method=" + method, tok=self.viewer)
            self.assertEqual(status, 200, method)
            w = r["weights"]
            self.assertEqual(len(w), 5)
            self.assertAlmostEqual(sum(x["weight_pct"] for x in w), 100.0, delta=0.5)
            self.assertTrue(all(x["weight_pct"] >= 0 for x in w))
            self.assertEqual(r["orders_placed"], 0)
        self.assertEqual(self.call("GET", "/api/v1/analytics/optimize?method=yolo", tok=self.viewer)[0], 422)

    def test_yield_curve_option_chain_fire_mc(self):
        status, curve = self.call("POST", "/api/v1/analytics/yield-curve", {"instruments": [
            {"type": "deposit", "years": 1, "rate_pct": 4.0}, {"type": "par", "years": 2, "rate_pct": 4.5},
            {"type": "par", "years": 5, "rate_pct": 5.0}],
            "bond": {"face": 1000, "coupon_rate_pct": 5.0, "years": 5, "frequency": 1}}, tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertEqual(len(curve["zero_curve"]), 3)
        self.assertAlmostEqual(curve["zero_curve"][0]["zero_rate_pct"], 4.0, delta=0.001)
        self.assertIn("bond_price", curve)
        self.assertGreater(curve["bond_price"]["price"], 900)
        status, chain = self.call("POST", "/api/v1/analytics/option-chain", {"spot": 100, "t_years": 1, "rate_pct": 5, "vol_pct": 20, "count": 2}, tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertEqual(len(chain["chain"]), 5)
        # put-call parity check on ATM row
        atm = next(r for r in chain["chain"] if abs(r["strike"] - 100) < 1e-9)
        self.assertAlmostEqual(atm["call"] - atm["put"], 100 - 100 * 2.718281828459045 ** -0.05, delta=0.05)
        # American put >= European put
        self.assertGreaterEqual(atm["put_american"], atm["put"] - 0.01)
        status, mc = self.call("POST", "/api/v1/analytics/fire-montecarlo", {"current_minor": 100000, "monthly_contribution_minor": 5000,
                                                                             "annual_spend_minor": 400000, "annual_return_pct": 5, "annual_vol_pct": 15, "years": 20, "runs": 200, "seed": 7}, tok=self.viewer)
        self.assertEqual(status, 200)
        mc2 = self.call("POST", "/api/v1/analytics/fire-montecarlo", {"current_minor": 100000, "monthly_contribution_minor": 5000,
                                                                      "annual_spend_minor": 400000, "annual_return_pct": 5, "annual_vol_pct": 15, "years": 20, "runs": 200, "seed": 7}, tok=self.viewer)[1]
        self.assertEqual(mc["probability_reached_within_years_pct"], mc2["probability_reached_within_years_pct"])  # deterministic seed
        self.assertIn("p50", mc["final_balance_percentiles_minor"])
        self.assertTrue(mc["simulated"]); self.assertFalse(mc["guaranteed"])

    def test_sentiment_anomaly_walkforward_marketmaking(self):
        _, s = self.call("POST", "/api/v1/ai/sentiment", {"texts": ["profits surge record high", "not strong and risks crash", "flat day"]}, tok=self.viewer)
        self.assertEqual(s["results"][0]["label"], "positive")
        self.assertEqual(s["results"][1]["label"], "negative")
        self.assertEqual(s["results"][2]["label"], "neutral")
        for i in range(5):
            self.call("POST", "/api/v1/journal-entries", {"ref": "anom-%d" % i, "description": "small", "lines": [
                {"account_code": "1000", "direction": "debit", "amount_minor": 100}, {"account_code": "2000", "direction": "credit", "amount_minor": 100}]}, tok=self.trader)
        _, a = self.call("POST", "/api/v1/risk/anomaly-check", {"amount_minor": 99999999, "symbol": "BTC"}, tok=self.viewer)
        self.assertEqual(a["risk_band"], "high")
        self.assertTrue(a["flags"])
        status, wf = self.call("POST", "/api/v1/ai/walk-forward", {"strategy": "momentum", "symbol": "BTC", "days": 240, "folds": 3}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertEqual(wf["folds"], 3)
        self.assertIn("combined_out_of_sample_return_pct", wf)
        self.assertTrue(all("selected_params" in f for f in wf["folds_detail"]))
        status, mm = self.call("POST", "/api/v1/ai/backtests/market-making", {"symbol": "BTC", "days": 60}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertEqual(mm["strategy"], "market_making")
        self.assertIn("fills", mm)

    def test_prometheus_metrics_and_ws(self):
        status, headers, body = self.app.handle("GET", "/metrics", {}, b"")
        self.assertEqual(status, 200)
        self.assertIn("text/plain", headers["Content-Type"])
        text = body.decode()
        self.assertIn("financial_system_requests_total", text)
        self.assertIn('financial_system_info{version=', text)
        # websocket handshake + event receipt using a raw socket against a real server
        from financial_system.api import make_server
        import socket, struct
        srv = make_server(self.db, host="127.0.0.1", port=0)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True); t.start()
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            conn.request("POST", "/api/v1/auth/login", json.dumps({"email": TRADER[0], "password": TRADER[1]}), {"Content-Type": "application/json"})
            tok = json.loads(conn.getresponse().read())["token"]
            key = base64.b64encode(os.urandom(16)).decode()
            sock = socket.create_connection(("127.0.0.1", port), timeout=5)
            req = ("GET /ws HTTP/1.1\r\nHost: 127.0.0.1\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                   "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % key)
            sock.sendall(req.encode())
            raw0 = b""
            sock.settimeout(3)
            while b"\r\n\r\n" not in raw0:
                raw0 += sock.recv(4096)
            head, _, buf = raw0.partition(b"\r\n\r\n")
            resp = head.decode("latin-1")
            self.assertIn("101", resp.splitlines()[0])
            self.assertIn("Sec-WebSocket-Accept", resp)
            # wait for the server hello frame (subscription registered before hello is sent)
            for _ in range(20):
                if b"hello" in buf:
                    break
                try:
                    buf += sock.recv(4096)
                except socket.timeout:
                    break
            self.assertIn(b"hello", buf)
            # trigger an alert event and wait for it
            from financial_system import ws as wsm
            wsm.BUS.publish("alert.created", {"test": True})
            for _ in range(20):
                if b"alert.created" in buf:
                    break
                try:
                    buf += sock.recv(4096)
                except socket.timeout:
                    break
            self.assertIn(b"alert.created", buf)
            sock.close()
            conn.close()
        finally:
            srv.shutdown(); srv.server_close()


class TestAnalyticsUnitV51(unittest.TestCase):
    def test_yield_curve_par_bootstrap_exact(self):
        c = analytics2.yield_curve([{"type": "deposit", "years": 1, "rate_pct": 4.0}, {"type": "par", "years": 2, "rate_pct": 4.5}])
        # par 2y: solve z2 such that 4.5/1.04 + 104.5/(1+z2)^2 = 100
        c_pv = 4.5 / 1.04
        z2 = ((104.5) / (100 - c_pv)) ** 0.5 - 1.0
        self.assertAlmostEqual(c["zero_curve"][1]["zero_rate_pct"], z2 * 100, delta=0.01)

    def test_fix_checksum_valid(self):
        msg = messaging.build_fix_new_order({"symbol": "ETH", "side": "sell", "qty": 2, "order_type": "market", "client_order_id": "X"})
        self.assertTrue(msg.startswith("8=FIX.4.4\x019="))
        self.assertTrue(msg.endswith("\x01"))
        idx = msg.rindex("\x0110=")
        body = msg[: idx + 1]
        calc = sum(body.encode()) % 256
        self.assertEqual(msg[-4:-1], "%03d" % calc)


if __name__ == "__main__":
    unittest.main()
