"""Offline synthetic regressions: a replay must match the original intent."""
from concurrent.futures import ThreadPoolExecutor
import sqlite3
from test_financial_system import ApiTestCase


class TestPaperOrderIdentity(ApiTestCase):
    def test_exact_retry_but_different_intent_conflicts(self):
        status, original = self.order(client_order_id="paper-replay")
        self.assertEqual(status, 200)
        status, retry = self.order(client_order_id="paper-replay")
        self.assertEqual((status, retry["id"]), (200, original["id"]))
        for changes in ({"qty":0.002}, {"side":"sell"}, {"mode":"research"},
                        {"order_type":"limit","limit_price_minor":100}):
            with self.subTest(changes=changes):
                status, result = self.order(client_order_id="paper-replay", **changes)
                self.assertEqual(status, 409, result)
        _, orders = self.call("GET", "/api/v1/orders", tok=self.viewer)
        self.assertEqual(len([o for o in orders["orders"]
                              if o["client_order_id"]=="paper-replay"]),1)

    def test_retry_identity_is_not_transferable_between_actors(self):
        status, original = self.order(client_order_id="paper-actor")
        self.assertEqual(status, 200)
        status, result = self.order(tok=self.admin, client_order_id="paper-actor")
        self.assertEqual(status, 409, result)

    def test_boolean_quantity_is_not_numeric_order_intent(self):
        status, result = self.order(client_order_id="paper-bool",qty=True)
        self.assertEqual(status, 422, result)

    def test_concurrent_exact_retries_one_paper_settlement(self):
        def invoke(_):
            return self.order(client_order_id="paper-concurrent")
        with ThreadPoolExecutor(max_workers=4) as pool:
            responses = list(pool.map(invoke, range(4)))
        self.assertTrue(all(status == 200 for status, _ in responses), responses)
        self.assertEqual(len({r["id"] for _, r in responses}), 1)
        _, orders = self.call("GET", "/api/v1/orders", tok=self.viewer)
        self.assertEqual(len([o for o in orders["orders"]
                              if o["client_order_id"]=="paper-concurrent"]),1)
        with sqlite3.connect(self.db) as db:
            order_id = responses[0][1]["id"]
            self.assertEqual(db.execute("SELECT COUNT(*) FROM journal_entries WHERE ref=?",
                                        (f"order-{order_id}-fill",)).fetchone()[0], 1)

    def test_approval_ref_not_silently_truncated(self):
        status, result = self.order(client_order_id="paper-ref", approval_ref="x"*121)
        self.assertEqual(status, 422, result)
