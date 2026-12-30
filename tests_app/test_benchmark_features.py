"""Tests for benchmark-driven enhancements: advanced order types & TIF,
order book, bond/option analytics, risk analytics, stress test, FIRE,
screener, alert rules, dividend posting and CSV export."""

import json
import math
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from test_financial_system import ADMIN, TRADER, VIEWER, ApiTestCase  # noqa: E402

from financial_system import analytics  # noqa: E402


class TestAdvancedOrders(ApiTestCase):
    def _order(self, **kw):
        payload = {"client_order_id": "adv-%s" % abs(hash(tuple(sorted(kw.items())))), "symbol": "BTC",
                   "side": "buy", "qty": 0.001, "mode": "paper"}
        payload.update(kw)
        return self.call("POST", "/api/v1/orders", payload, tok=self.trader)

    def test_stop_order_rests_then_triggers_and_fills(self):
        status, o = self._order(client_order_id="stop-1", order_type="stop", stop_price_minor=1)
        self.assertEqual(status, 200)
        self.assertEqual(o["status"], "accepted")
        self.assertIn("awaiting trigger", o["reason"])
        self.assertEqual(o["stop_price_minor"], 1)
        status, ev = self.call("POST", "/api/v1/orders/evaluate-triggers", {}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertEqual(ev["triggered"], 1)
        self.assertEqual(ev["results"][0]["action"], "filled")
        _, o2 = self.call("GET", "/api/v1/orders/%d" % o["id"], tok=self.viewer)
        self.assertEqual(o2["status"], "filled")
        self.assertIsNotNone(o2["triggered_at"])

    def test_stop_buy_not_triggered_below_stop_price(self):
        _, ticker = self.call("GET", "/api/v1/prices/BTC", tok=self.viewer)
        _, o = self._order(client_order_id="stop-high", order_type="stop", stop_price_minor=ticker["price_minor"] + 500000)
        self.assertEqual(o["status"], "accepted")
        _, ev = self.call("POST", "/api/v1/orders/evaluate-triggers", {}, tok=self.trader)
        self.assertEqual(ev["triggered"], 0)
        _, o2 = self.call("GET", "/api/v1/orders/%d" % o["id"], tok=self.viewer)
        self.assertEqual(o2["status"], "accepted")

    def test_stop_sell_triggers_when_price_at_or_below_stop(self):
        self.order(client_order_id="adv-sell-buy")
        _, ticker = self.call("GET", "/api/v1/prices/BTC", tok=self.viewer)
        _, o = self._order(client_order_id="stop-sell", side="sell", order_type="stop",
                           stop_price_minor=ticker["price_minor"] + 1)
        self.assertEqual(o["status"], "accepted")
        _, ev = self.call("POST", "/api/v1/orders/evaluate-triggers", {}, tok=self.trader)
        self.assertEqual(ev["results"][0]["action"], "filled")

    def test_stop_limit_rests_if_limit_not_marketable_then_fills_when_marketable(self):
        _, o = self._order(client_order_id="sl-1", order_type="stop_limit", stop_price_minor=1,
                           limit_price_minor=1, time_in_force="gtc")
        self.assertEqual(o["status"], "accepted")
        _, ev = self.call("POST", "/api/v1/orders/evaluate-triggers", {}, tok=self.trader)
        self.assertEqual(ev["results"][0]["action"], "triggered_limit_resting")
        _, o2 = self.call("GET", "/api/v1/orders/%d" % o["id"], tok=self.viewer)
        self.assertEqual(o2["status"], "accepted")
        self.assertIsNotNone(o2["triggered_at"])
        # now make the limit marketable by raising it above market via a new order check: simulate by direct update
        from financial_system.db import connect
        conn = connect(self.db)
        conn.execute("UPDATE orders SET limit_price_minor = 999999999 WHERE id = ?", (o["id"],))
        conn.close()
        _, ev2 = self.call("POST", "/api/v1/orders/evaluate-triggers", {}, tok=self.trader)
        self.assertEqual(ev2["results"][0]["action"], "filled")
        _, o3 = self.call("GET", "/api/v1/orders/%d" % o["id"], tok=self.viewer)
        self.assertEqual(o3["status"], "filled")

    def test_ioc_and_fok_cancel_when_not_marketable(self):
        for tif in ("ioc", "fok"):
            status, o = self._order(client_order_id="tif-" + tif, order_type="limit", limit_price_minor=1, time_in_force=tif)
            self.assertEqual(status, 200)
            self.assertEqual(o["status"], "cancelled")
            self.assertIn(tif + "_not_filled", o["reason"])
            self.assertEqual(o["time_in_force"], tif)

    def test_day_order_expires_on_evaluation(self):
        _, ticker = self.call("GET", "/api/v1/prices/BTC", tok=self.viewer)
        _, o = self._order(client_order_id="day-1", order_type="limit", limit_price_minor=1, time_in_force="day")
        self.assertEqual(o["status"], "accepted")
        self.assertTrue(o["expires_at"].endswith("T23:59:59Z"))
        from financial_system.db import connect
        conn = connect(self.db)
        conn.execute("UPDATE orders SET expires_at = '2000-01-01T00:00:00Z' WHERE id = ?", (o["id"],))
        conn.close()
        _, ev = self.call("POST", "/api/v1/orders/evaluate-triggers", {}, tok=self.trader)
        self.assertEqual(ev["expired"], 1)
        _, o2 = self.call("GET", "/api/v1/orders/%d" % o["id"], tok=self.viewer)
        self.assertEqual(o2["status"], "cancelled")
        self.assertEqual(o2["reason"], "expired")

    def test_validation_of_advanced_order_fields(self):
        self.assertEqual(self._order(client_order_id="v1", order_type="stop")[1]["error"]["code"], "invalid_stop_price")
        self.assertEqual(self._order(client_order_id="v2", order_type="stop_limit", stop_price_minor=1)[1]["error"]["code"], "invalid_limit_price")
        self.assertEqual(self._order(client_order_id="v3", order_type="limit", limit_price_minor=1, time_in_force="yolo")[1]["error"]["code"], "invalid_time_in_force")
        self.assertEqual(self._order(client_order_id="v4", order_type="stop", stop_price_minor=1, time_in_force="ioc")[1]["error"]["code"], "invalid_time_in_force")
        self.assertEqual(self.call("POST", "/api/v1/orders/evaluate-triggers", {}, tok=self.viewer)[0], 403)

    def test_stop_price_used_for_risk_preview(self):
        # stop far above market → notional evaluated at stop price and rejected by risk limits
        _, o = self._order(client_order_id="stop-risk", order_type="stop", stop_price_minor=10 ** 9)
        self.assertEqual(o["status"], "risk_rejected")


class TestOrderBookAndAnalytics(ApiTestCase):
    def test_orderbook(self):
        status, ob = self.call("GET", "/api/v1/market/orderbook/BTC?depth=5", tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertEqual(len(ob["bids"]), 5)
        self.assertEqual(len(ob["asks"]), 5)
        self.assertLess(ob["best_bid_minor"], ob["best_ask_minor"])
        self.assertEqual(ob["spread_minor"], ob["best_ask_minor"] - ob["best_bid_minor"])
        self.assertTrue(ob["simulated"])
        self.assertEqual(self.call("GET", "/api/v1/market/orderbook/NOPE", tok=self.viewer)[0], 404)
        self.assertEqual(self.call("GET", "/api/v1/market/orderbook/BTC")[0], 401)

    def test_bond_price_par_ytm_duration(self):
        status, b = self.call("POST", "/api/v1/analytics/bond", {"face": 1000, "coupon_rate_pct": 5, "years": 10, "yield_pct": 5, "frequency": 2}, tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertAlmostEqual(b["price_per_100"], 100.0, delta=0.01)
        self.assertAlmostEqual(b["ytm_pct"], 5.0, delta=0.001)
        self.assertGreater(b["macauley_duration_years"], 0)
        self.assertLess(b["macauley_duration_years"], 10)
        self.assertEqual(b["dv01_minor_per_1bp"] < 0, True)
        self.assertGreater(b["convexity"], 0)
        # lower yield → higher price
        low = self.call("POST", "/api/v1/analytics/bond", {"face": 1000, "coupon_rate_pct": 5, "years": 10, "yield_pct": 3}, tok=self.viewer)[1]
        self.assertGreater(low["clean_price"], b["clean_price"])
        # solve YTM from price
        solved = self.call("POST", "/api/v1/analytics/bond", {"face": 1000, "coupon_rate_pct": 5, "years": 10, "yield_pct": 0, "price": low["clean_price"]}, tok=self.viewer)[1]
        self.assertAlmostEqual(solved["ytm_pct"], 3.0, delta=0.01)
        # accrued interest
        accr = self.call("POST", "/api/v1/analytics/bond", {"face": 1000, "coupon_rate_pct": 5, "years": 10, "yield_pct": 5, "accrued_days": 90}, tok=self.viewer)[1]
        self.assertAlmostEqual(accr["accrued_interest_minor"], 12.5, delta=0.01)
        self.assertEqual(self.call("POST", "/api/v1/analytics/bond", {"face": 1000, "coupon_rate_pct": 5, "years": 10, "yield_pct": 5, "frequency": 3}, tok=self.viewer)[1]["error"]["code"], "invalid_frequency")

    def test_option_greeks_parity_and_implied_vol(self):
        status, c = self.call("POST", "/api/v1/analytics/option", {"spot": 100, "strike": 100, "t_years": 1, "rate_pct": 5, "vol_pct": 20, "option_type": "call"}, tok=self.viewer)
        self.assertEqual(status, 200)
        _, p = self.call("POST", "/api/v1/analytics/option", {"spot": 100, "strike": 100, "t_years": 1, "rate_pct": 5, "vol_pct": 20, "option_type": "put"}, tok=self.viewer)
        # put-call parity: C - P = S - K e^{-rT}
        rhs = 100 - 100 * math.exp(-0.05 * 1)
        self.assertAlmostEqual(c["price"] - p["price"], rhs, delta=0.02)
        self.assertGreater(c["delta"], 0.5)
        self.assertLess(c["delta"], 1.0)
        self.assertLess(p["delta"], 0)
        self.assertAlmostEqual(c["gamma"], p["gamma"], delta=1e-6)
        self.assertGreater(c["vega_per_1pct_vol"], 0)
        self.assertLess(c["theta_per_day"], 0)
        _, iv = self.call("POST", "/api/v1/analytics/option", {"spot": 100, "strike": 105, "t_years": 0.5, "rate_pct": 4, "vol_pct": 25, "option_type": "put", "market_price": 3.5}, tok=self.viewer)
        self.assertGreater(iv["implied_vol_pct"], 0)
        # implied vol from our own price must round-trip to the input vol
        _, rt = self.call("POST", "/api/v1/analytics/option", {"spot": 100, "strike": 110, "t_years": 0.75, "rate_pct": 3, "vol_pct": 22, "option_type": "call", "market_price": self.call("POST", "/api/v1/analytics/option", {"spot": 100, "strike": 110, "t_years": 0.75, "rate_pct": 3, "vol_pct": 22, "option_type": "call"}, tok=self.viewer)[1]["price"]}, tok=self.viewer)
        self.assertAlmostEqual(rt["implied_vol_pct"], 22.0, delta=0.2)
        self.assertEqual(self.call("POST", "/api/v1/analytics/option", {"spot": 100, "strike": 100, "t_years": 1, "rate_pct": 5, "vol_pct": 20, "option_type": "straddle"}, tok=self.viewer)[1]["error"]["code"], "invalid_option_type")

    def test_risk_analytics_and_stress_and_kelly(self):
        status, r = self.call("GET", "/api/v1/analytics/risk", tok=self.viewer)
        self.assertEqual(status, 200)
        corr = r["correlation"]["correlation"]
        for s in r["correlation"]["symbols"]:
            self.assertAlmostEqual(corr[s][s], 1.0, delta=1e-6)
        self.assertFalse(r["portfolio"]["available"])  # no positions
        self.assertFalse(r["kelly"]["available"])       # no trades
        # buy, sell half → realised trade exists, position open
        self.order(client_order_id="rk-buy", qty=0.002)
        self.order(client_order_id="rk-sell", side="sell", qty=0.001)
        _, r2 = self.call("GET", "/api/v1/analytics/risk", tok=self.viewer)
        self.assertTrue(r2["portfolio"]["available"])
        self.assertGreater(r2["portfolio"]["var95_1d_pct"], 0)
        self.assertGreaterEqual(r2["portfolio"]["var99_1d_pct"], r2["portfolio"]["var95_1d_pct"])
        self.assertGreaterEqual(r2["portfolio"]["cvar95_1d_pct"], r2["portfolio"]["var95_1d_pct"])
        self.assertTrue(r2["kelly"]["available"])
        self.assertEqual(r2["kelly"]["trades"], 1)
        self.assertIn("kelly_fraction", r2["kelly"])
        # stress test
        status, s = self.call("POST", "/api/v1/analytics/stress", {"scenario": "crypto_crash"}, tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertLess(s["estimated_impact_minor"], 0)
        self.assertEqual(s["shocks_pct"], {"crypto": -30.0})
        _, custom = self.call("POST", "/api/v1/analytics/stress", {"shocks": {"crypto": 10, "etf": -5}}, tok=self.viewer)
        self.assertIn("crypto", custom["shocks_pct"])
        self.assertEqual(self.call("POST", "/api/v1/analytics/stress", {"scenario": "nope"}, tok=self.viewer)[0], 422)
        self.assertEqual(self.call("POST", "/api/v1/analytics/stress", {"shocks": {"art": 5}}, tok=self.viewer)[0], 422)
        status, scen = self.call("GET", "/api/v1/analytics/scenarios", tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(scen["scenarios"]), 4)

    def test_fire_projection_and_screener(self):
        status, f = self.call("POST", "/api/v1/analytics/fire", {"current_minor": 100000, "monthly_contribution_minor": 5000,
                                                                 "annual_return_pct": 5, "annual_spend_minor": 400000,
                                                                 "withdrawal_rate_pct": 4, "inflation_pct": 2.5}, tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertEqual(f["fi_number_minor"], 10000000.0)
        self.assertGreater(f["months_to_fi"], 0)
        self.assertGreater(f["years_to_fi"], 0)
        self.assertTrue(f["simulated"])
        self.assertFalse(f["guaranteed"])
        self.assertEqual(self.call("POST", "/api/v1/analytics/fire", {"current_minor": 0, "monthly_contribution_minor": 0, "annual_return_pct": 5, "annual_spend_minor": 0}, tok=self.viewer)[0], 200)
        status, scr = self.call("GET", "/api/v1/analytics/screener", tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertEqual(scr["count"], 5)
        mom = scr["results"][0]["momentum_30d"]
        _, filtered = self.call("GET", "/api/v1/analytics/screener?min_momentum_30d=%s" % (mom + 0.01), tok=self.viewer)
        self.assertLess(filtered["count"], 5)
        _, volf = self.call("GET", "/api/v1/analytics/screener?max_vol_pct=1", tok=self.viewer)
        self.assertEqual(volf["count"], 0)
        self.assertEqual(self.call("GET", "/api/v1/analytics/screener?min_momentum_30d=abc", tok=self.viewer)[0], 422)


class TestAlertRulesDividendExport(ApiTestCase):
    def test_alert_rules_crud_and_evaluate_dedupe(self):
        status, rule = self.call("POST", "/api/v1/alert-rules", {"name": "BTC above 1", "kind": "price_above", "symbol": "BTC", "threshold": 1}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertEqual(rule["kind"], "price_above")
        _, lst = self.call("GET", "/api/v1/alert-rules", tok=self.viewer)
        self.assertEqual(len(lst["rules"]), 1)
        status, ev = self.call("POST", "/api/v1/alert-rules/evaluate", {}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertEqual(len(ev["triggered"]), 1)
        _, alerts = self.call("GET", "/api/v1/alerts", tok=self.viewer)
        self.assertTrue(any(a["code"] == "rule:%d" % rule["id"] for a in alerts["alerts"]))
        # second evaluation must not duplicate the unacknowledged alert
        _, ev2 = self.call("POST", "/api/v1/alert-rules/evaluate", {}, tok=self.trader)
        self.assertEqual(ev2["triggered"], [])
        # viewer cannot create; invalid kinds rejected; delete works
        self.assertEqual(self.call("POST", "/api/v1/alert-rules", {"name": "x", "kind": "price_above", "symbol": "BTC", "threshold": 1}, tok=self.viewer)[0], 403)
        self.assertEqual(self.call("POST", "/api/v1/alert-rules", {"name": "x", "kind": "moon", "symbol": "BTC", "threshold": 1}, tok=self.trader)[0], 422)
        self.assertEqual(self.call("POST", "/api/v1/alert-rules", {"name": "x", "kind": "price_above", "symbol": "NOPE", "threshold": 1}, tok=self.trader)[0], 422)
        status, d = self.call("DELETE", "/api/v1/alert-rules/%d" % rule["id"], None, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertTrue(d["deleted"])
        _, lst2 = self.call("GET", "/api/v1/alert-rules", tok=self.viewer)
        self.assertEqual(lst2["rules"], [])

    def test_drawdown_and_var_alert_rules(self):
        from financial_system.db import connect
        conn = connect(self.db)
        conn.execute("UPDATE system_state SET value = '10000000' WHERE key = 'peak_equity_minor'")
        conn.close()
        self.call("POST", "/api/v1/alert-rules", {"name": "dd", "kind": "drawdown_pct_above", "threshold": 0.0001}, tok=self.trader)
        self.call("POST", "/api/v1/alert-rules", {"name": "var", "kind": "var95_above", "symbol": "BTC", "threshold": 0.0001}, tok=self.trader)
        _, ev = self.call("POST", "/api/v1/alert-rules/evaluate", {}, tok=self.trader)
        self.assertEqual(len(ev["triggered"]), 2)

    def test_dividend_posting_idempotent_and_balanced(self):
        status, entry = self.call("POST", "/api/v1/ledger/dividend", {"symbol": "SPY", "amount_minor": 500, "ref": "div-test-1"}, tok=self.trader)
        self.assertEqual(status, 200)
        postings = {p["account_code"]: (p["direction"], p["amount_minor"]) for p in entry["postings"]}
        self.assertEqual(postings["1000"], ("debit", 500))
        self.assertEqual(postings["4000"], ("credit", 500))
        _, replay = self.call("POST", "/api/v1/ledger/dividend", {"symbol": "SPY", "amount_minor": 500, "ref": "div-test-1"}, tok=self.trader)
        self.assertEqual(replay["id"], entry["id"])
        _, trial = self.call("GET", "/api/v1/reports/trial-balance", tok=self.viewer)
        self.assertTrue(trial["balanced"])
        self.assertEqual(self.call("POST", "/api/v1/ledger/dividend", {"symbol": "NOPE", "amount_minor": 5}, tok=self.trader)[0], 404)
        self.assertEqual(self.call("POST", "/api/v1/ledger/dividend", {"symbol": "SPY", "amount_minor": 0}, tok=self.trader)[0], 422)
        self.assertEqual(self.call("POST", "/api/v1/ledger/dividend", {"symbol": "SPY", "amount_minor": 5}, tok=self.viewer)[0], 403)

    def test_csv_exports(self):
        self.order(client_order_id="csv-1")
        for dataset, needle in (("orders", "client_order_id"), ("positions", "avg_cost_minor"),
                                ("trial-balance", "debits_minor"), ("snapshots", "equity_minor"),
                                ("journal", "account_code")):
            status, headers, body = self.app.handle("GET", f"/api/v1/reports/export?dataset={dataset}",
                                                    {"Authorization": "Bearer " + self.viewer}, b"", remote=self.ip)
            self.assertEqual(status, 200, dataset)
            self.assertIn("text/csv", headers.get("Content-Type", ""))
            text = body.decode()
            self.assertIn(needle, text.splitlines()[0], dataset)
            self.assertGreaterEqual(len(text.splitlines()), 2, dataset)
            self.assertIn("attachment", headers.get("Content-Disposition", ""))
        status, _, _ = self.app.handle("GET", "/api/v1/reports/export?dataset=secrets", {"Authorization": "Bearer " + self.viewer}, b"", remote=self.ip)
        self.assertEqual(status, 422)
        self.assertEqual(self.call("GET", "/api/v1/reports/export?dataset=orders")[0], 401)


class TestAnalyticsUnit(unittest.TestCase):
    def test_bond_price_solver_and_option_math(self):
        p = analytics.bond_price(1000, 5, 10, 5)
        self.assertAlmostEqual(p, 1000.0, delta=0.01)
        bs = analytics.black_scholes(100, 100, 1, 0.05, 0.2, "call")
        self.assertAlmostEqual(bs["price"], 10.4506, delta=0.01)
        self.assertAlmostEqual(bs["delta"], 0.6368, delta=0.001)
        self.assertAlmostEqual(bs["gamma"], 0.01876, delta=0.0005)

    def test_fire_reachable_and_unreachable(self):
        f = analytics.fire_projection(0, 100000, 5.0, 100000, 4.0, 0.0)
        self.assertIsNotNone(f["months_to_fi"])
        self.assertLessEqual(f["years_to_fi"], 8)  # ~2.5m target with 100k/mo at 5%
        g = analytics.fire_projection(0, 0, 5.0, 100000, 4.0, 0.0)
        self.assertIsNone(g["months_to_fi"])


if __name__ == "__main__":
    unittest.main()
