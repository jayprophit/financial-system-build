"""API regressions against synthetic paper-only orders and disposable SQLite data."""

import json
import multiprocessing
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from unittest.mock import patch

from financial_system.db import connect
from financial_system.store_audit import verify_audit_chain

from test_financial_system import ApiTestCase


def _submit_independent_paper_order(db, token, key, qty, barrier, results):
    """Separate Python process, hence independent trading and audit locks."""
    from financial_system.api import App
    try:
        app = App(db)
        barrier.wait(timeout=10)
        payload = json.dumps({"client_order_id": key, "symbol": "BTC", "side": "buy",
                              "qty": qty, "mode": "paper"}).encode()
        status, _, raw = app.handle("POST", "/api/v1/orders",
                                    {"Authorization": "Bearer " + token}, payload)
        results.put((status, json.loads(raw)))
    except Exception as exc:
        results.put((500, {"error": type(exc).__name__, "message": str(exc)}))


class TestPaperSettlementBoundary(ApiTestCase):
    def limit(self, key, value):
        status, data = self.call(
            "PUT", "/api/v1/risk/limits",
            {"scope": "global", "key": key, "value_minor": value}, tok=self.admin)
        self.assertEqual(status, 200, data)

    def quote(self):
        status, data = self.call("GET", "/api/v1/prices/BTC", tok=self.viewer)
        self.assertEqual(status, 200, data)
        return data["price_minor"]

    def counts(self):
        conn = connect(self.db)
        try:
            return tuple(conn.execute("SELECT COUNT(*) FROM " + table).fetchone()[0]
                         for table in ("orders", "journal_entries", "postings", "positions", "audit_log"))
        finally:
            conn.close()

    def test_buy_risk_uses_market_slippage_not_optimistic_quote(self):
        price = self.quote()
        qty = 0.01
        quoted_notional = round(qty * price)
        actual_notional = round(qty * (price + round(price * 3 / 10000)))
        self.assertGreater(actual_notional, quoted_notional)
        self.limit("max_order_notional_minor", quoted_notional)
        status, order = self.order(client_order_id="paper-market-cap", qty=qty)
        self.assertEqual(status, 200, order)
        self.assertEqual(order["status"], "risk_rejected")
        self.assertIn("max_order_notional_exceeded", order["reason"])
        self.assertEqual(self.counts()[1:4], (1, 2, 0))

    def test_buy_risk_uses_marketable_limit_settlement_price(self):
        price = self.quote()
        qty = 0.001
        self.limit("max_order_notional_minor", round(qty * price))
        status, order = self.order(client_order_id="paper-limit-cap", qty=qty,
                                   order_type="limit", limit_price_minor=price * 2)
        self.assertEqual(status, 200, order)
        self.assertEqual(order["status"], "risk_rejected")
        self.assertIn("max_order_notional_exceeded", order["reason"])
        self.assertEqual(self.counts()[1:4], (1, 2, 0))

    def test_cash_reserve_includes_fee_at_actual_paper_fill(self):
        price = self.quote()
        qty = 0.001
        actual_notional = round(qty * (price + round(price * 3 / 10000)))
        self.limit("min_reserve_minor", 100000 - actual_notional)
        status, order = self.order(client_order_id="paper-fee-reserve", qty=qty)
        self.assertEqual(status, 200, order)
        self.assertEqual(order["status"], "risk_rejected")
        self.assertIn("min_reserve_breached", order["reason"])
        self.assertEqual(self.counts()[1:4], (1, 2, 0))

    def test_first_resting_paper_order_uses_one_open_slot(self):
        price = max(1, self.quote() // 2)
        self.limit("max_open_orders", 1)
        status, first = self.order(client_order_id="paper-slot-1", order_type="limit",
                                   limit_price_minor=price)
        self.assertEqual(status, 200, first)
        self.assertEqual(first["status"], "accepted")
        status, blocked = self.order(client_order_id="paper-slot-2", order_type="limit",
                                     limit_price_minor=price)
        self.assertEqual(status, 200, blocked)
        self.assertEqual(blocked["status"], "risk_rejected")
        self.assertIn("max_open_orders_exceeded", blocked["reason"])
        status, result = self.call("POST", "/api/v1/orders/%d/cancel" % first["id"], {}, tok=self.trader)
        self.assertEqual(status, 200, result)
        status, next_order = self.order(client_order_id="paper-slot-3", order_type="limit",
                                        limit_price_minor=price)
        self.assertEqual(status, 200, next_order)
        self.assertEqual(next_order["status"], "accepted")

    def test_sub_minor_paper_buy_is_rejected_before_ledger_settlement(self):
        status, order = self.order(client_order_id="paper-zero", qty=1e-12)
        self.assertEqual(status, 200, order)
        self.assertEqual(order["status"], "risk_rejected")
        self.assertIn("paper_notional_nonpositive", order["reason"])
        self.assertEqual(self.counts()[1:4], (1, 2, 0))

    def test_zero_pnl_sell_omits_zero_posting_and_preserves_balance(self):
        # Synthetic fixed quote with sub-minor slippage, not external market data.
        with patch("financial_system.marketdata.SimulatedMarketData.get_ticker",
                   return_value={"price_minor": 1000}):
            status, bought = self.order(client_order_id="paper-flat-buy", qty=1)
            self.assertEqual(status, 200, bought)
            self.assertEqual(bought["status"], "filled")
            status, sold = self.order(client_order_id="paper-flat-sell", side="sell", qty=1)
            self.assertEqual(status, 200, sold)
            self.assertEqual(sold["status"], "filled")
        conn = connect(self.db)
        try:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM positions").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT SUM(CASE WHEN p.direction='debit' THEN p.amount_minor ELSE -p.amount_minor END) "
                                          "FROM postings p JOIN accounts a ON a.id=p.account_id WHERE a.code='1000'").fetchone()[0], 99998)
            self.assertTrue(verify_audit_chain(conn)[0])
        finally:
            conn.close()

    def test_failure_after_ledger_and_position_write_rolls_back_whole_order(self):
        conn = connect(self.db)
        try:
            conn.execute("CREATE TRIGGER paper_test_fault BEFORE UPDATE ON orders "
                         "WHEN NEW.status='filled' BEGIN SELECT RAISE(ABORT, 'injected fill fault'); END")
        finally:
            conn.close()
        start = self.counts()
        status, result = self.order(client_order_id="paper-fault")
        self.assertEqual(status, 500, result)
        self.assertEqual(self.counts(), start, "no partial order, posting, position or audit may survive")
        conn = connect(self.db)
        try:
            conn.execute("DROP TRIGGER paper_test_fault")
        finally:
            conn.close()
        status, order = self.order(client_order_id="paper-fault")
        self.assertEqual(status, 200, order)
        self.assertEqual(order["status"], "filled")
        self.assertEqual(self.counts()[0:4], (1, 2, 5, 1))

    def test_distinct_concurrent_buy_intents_cannot_cross_reserve(self):
        price = self.quote()
        qty = 0.01
        actual = round(qty * (price + round(price * 3 / 10000)))
        fee = max(1, round(actual * 10 / 10000))
        # Leave enough cash above reserve for exactly one synthetic settlement.
        self.limit("min_reserve_minor", 100000 - actual - fee)
        # Deliberately bypass only the process-local trading lock to exercise
        # the durable database boundary used by separate processes.
        with patch("financial_system.trading._LOCK", nullcontext()):
            with ThreadPoolExecutor(max_workers=2) as executor:
                results = list(executor.map(lambda n: self.order(
                    client_order_id="paper-concurrent-%d" % n, qty=qty), range(2)))
        self.assertTrue(all(status == 200 for status, _ in results), results)
        self.assertEqual(sorted(x["status"] for _, x in results), ["filled", "risk_rejected"])
        self.assertEqual(self.counts()[0:4], (2, 2, 5, 1))
        conn = connect(self.db)
        try:
            self.assertTrue(verify_audit_chain(conn)[0])
        finally:
            conn.close()

    def test_fee_exhausting_sell_does_not_leave_partial_order_or_posting(self):
        with patch("financial_system.marketdata.SimulatedMarketData.get_ticker",
                   return_value={"price_minor": 1}):
            status, bought = self.order(client_order_id="paper-one-minor-buy", qty=1)
            self.assertEqual(status, 200, bought)
            self.assertEqual(bought["status"], "filled")
            status, sold = self.order(client_order_id="paper-one-minor-sell", side="sell", qty=1)
            self.assertEqual(status, 200, sold)
            self.assertEqual(sold["status"], "risk_rejected")
            self.assertIn("paper_sell_net_nonpositive", sold["reason"])
        self.assertEqual(self.counts()[0:4], (2, 2, 5, 1))

    def test_paper_sell_cannot_exceed_exact_quantity_by_epsilon(self):
        status, bought = self.order(client_order_id="paper-epsilon-buy", qty=0.001)
        self.assertEqual(status, 200, bought)
        self.assertEqual(bought["status"], "filled")
        status, sold = self.order(client_order_id="paper-epsilon-sell", side="sell", qty=0.0010000005)
        self.assertEqual(status, 200, sold)
        self.assertEqual(sold["status"], "risk_rejected")
        self.assertIn("insufficient_position", sold["reason"])
        self.assertEqual(self.counts()[0:4], (2, 2, 5, 1))

    def test_unrepresentable_paper_settlement_fails_closed(self):
        status, order = self.order(client_order_id="paper-overflow", qty=1e9,
                                   order_type="limit", limit_price_minor=2**63-1)
        self.assertEqual(status, 200, order)
        self.assertEqual(order["status"], "risk_rejected")
        self.assertIn("paper_settlement_out_of_range", order["reason"])
        self.assertEqual(self.counts()[1:4], (1, 2, 0))


    def test_independent_processes_share_the_paper_reserve_boundary(self):
        price = self.quote()
        qty = 0.01
        actual = round(qty * (price + round(price * 3 / 10000)))
        fee = max(1, round(actual * 10 / 10000))
        reserve = 100000 - actual - fee
        self.limit("min_reserve_minor", reserve)
        ctx = multiprocessing.get_context("spawn")
        barrier = ctx.Barrier(2)
        queue = ctx.Queue()
        processes = [ctx.Process(target=_submit_independent_paper_order,
                                 args=(self.db, self.trader, "paper-process-%d" % n, qty, barrier, queue))
                     for n in range(2)]
        try:
            for process in processes:
                process.start()
            results = [queue.get(timeout=20) for _ in processes]
            for process in processes:
                process.join(10)
                self.assertEqual(process.exitcode, 0)
        finally:
            for process in processes:
                if process.is_alive():
                    process.terminate()
                    process.join(5)
            queue.close()
            queue.join_thread()
        self.assertTrue(all(status == 200 for status, _ in results), results)
        self.assertEqual(sorted(x["status"] for _, x in results), ["filled", "risk_rejected"])
        self.assertEqual(self.counts()[0:4], (2, 2, 5, 1))
        conn = connect(self.db)
        try:
            actual_cash = conn.execute("SELECT SUM(CASE WHEN p.direction='debit' THEN p.amount_minor ELSE -p.amount_minor END) "
                                       "FROM postings p JOIN accounts a ON a.id=p.account_id WHERE a.code='1000'").fetchone()[0]
            self.assertEqual(actual_cash, reserve)
            self.assertTrue(verify_audit_chain(conn)[0])
        finally:
            conn.close()
