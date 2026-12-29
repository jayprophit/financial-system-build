"""Tests for the financial AI system layer (grounded in the analysed chat-feed documents)."""

import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from test_financial_system import ADMIN, TRADER, VIEWER, ApiTestCase  # noqa: E402

from financial_system.ai import backtest, features, knowledge, models, optimizer, regime, riskforecast  # noqa: E402
from financial_system.ai.service import AIIntelligenceService  # noqa: E402
from financial_system.db import connect, init_db  # noqa: E402


class TestAIFeaturesAndRegime(ApiTestCase):
    def test_features_are_deterministic_and_labelled_simulated(self):
        s1, f1 = self.call("GET", "/api/v1/ai/features/BTC", tok=self.viewer)
        s2, f2 = self.call("GET", "/api/v1/ai/features/BTC", tok=self.viewer)
        self.assertEqual((s1, s2), (200, 200))
        self.assertEqual(f1, f2)
        self.assertEqual(f1["price_source"], "simulated")
        for key in ("momentum_10d", "momentum_30d", "rsi14", "sma_gap_pct", "vol20_annualised_pct", "zscore_last_return"):
            self.assertIn(key, f1)
        self.assertEqual(f1["feature_names"], features.FEATURE_NAMES)

    def test_regime_classification_has_reasons_and_no_forecast_claim(self):
        status, r = self.call("GET", "/api/v1/ai/regime/ETH", tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertIn(r["trend"], ("up", "down", "sideways"))
        self.assertIn(r["volatility"], ("low", "normal", "high"))
        self.assertTrue(r["reasons"])
        self.assertIn("not a forecast", r["note"])
        self.assertTrue(r["label"].startswith("trend_"))

    def test_no_lookahead_in_feature_rows(self):
        # feature_row at index i must not change if later prices are appended
        closes = [100 + (i * 7) % 23 for i in range(120)]
        row = features.feature_row(closes, 80)
        self.assertEqual(len(row), len(features.FEATURE_NAMES))
        conn = connect(self.db)
        try:
            cs = features.candles(conn, "BTC", 120)
            vals = [float(c["price_minor"]) for c in cs]
            a = features.feature_row(vals, 70)
            b = features.feature_row(vals + [999999.0] * 30, 70)
            self.assertEqual(a, b)
        finally:
            conn.close()

    def test_analyze_includes_forecast_and_prediction_slot(self):
        status, a = self.call("GET", "/api/v1/ai/analyze/SPY", tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertIn("regime", a)
        self.assertIn("risk_forecast", a)
        self.assertIsNone(a["prediction"])  # no champion model trained yet
        self.assertEqual(a["price_source"], "simulated")


class TestAIRiskAndOptimiser(ApiTestCase):
    def test_risk_forecast_var_ordering_and_labels(self):
        status, f = self.call("GET", "/api/v1/ai/risk-forecast/BTC", tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertGreater(status, 0)
        self.assertGreater(f["var95_1d_pct"], 0)
        self.assertGreaterEqual(f["var99_1d_pct"], f["var95_1d_pct"])
        self.assertGreaterEqual(f["cvar95_1d_pct"], f["var95_1d_pct"])
        self.assertTrue(f["simulated"])
        self.assertIn("historical simulation", f["method"])

    def test_optimiser_weights_sum_to_100_capped_and_places_no_orders(self):
        before = len(self.call("GET", "/api/v1/orders", tok=self.viewer)[1]["orders"])
        status, o = self.call("GET", "/api/v1/ai/optimize", tok=self.viewer)
        self.assertEqual(status, 200)
        total = sum(w["weight_pct"] for w in o["weights"])
        self.assertAlmostEqual(total, 100.0, delta=0.5)
        cap = o["max_asset_class_pct"]
        by_class = {}
        for w in o["weights"]:
            by_class[w["asset_class"]] = by_class.get(w["asset_class"], 0.0) + w["weight_pct"]
        for cls, pct in by_class.items():
            self.assertLessEqual(pct, cap + 1.0, cls)
        self.assertEqual(o["orders_placed"], 0)
        after = len(self.call("GET", "/api/v1/orders", tok=self.viewer)[1]["orders"])
        self.assertEqual(before, after)

    def test_attribution_fifo_replay(self):
        _, buy = self.order(client_order_id="attr-buy", symbol="BTC", side="buy", qty=0.002)
        self.assertEqual(buy["status"], "filled")
        _, sell = self.order(client_order_id="attr-sell", symbol="BTC", side="sell", qty=0.001)
        self.assertEqual(sell["status"], "filled")
        status, attr = self.call("GET", "/api/v1/ai/attribution", tok=self.viewer)
        self.assertEqual(status, 200)
        btc = next(r for r in attr["by_symbol"] if r["symbol"] == "BTC")
        expected = (sell["filled_price_minor"] * 0.001) - (buy["filled_price_minor"] * 0.001) - buy["fee_minor"] - sell["fee_minor"]
        self.assertAlmostEqual(btc["realised_pnl_minor"], expected, delta=0.02)
        self.assertGreater(btc["open_qty"], 0)
        self.assertAlmostEqual(attr["total_pnl_minor"], attr["total_realised_minor"] + attr["total_unrealised_minor"], delta=0.02)


class TestAIBacktest(ApiTestCase):
    def test_backtest_metrics_bias_guards_and_determinism(self):
        status, r1 = self.call("POST", "/api/v1/ai/backtests", {"strategy": "momentum", "symbol": "BTC", "days": 150}, tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertTrue(r1["simulated"])
        self.assertEqual(r1["price_source"], "simulated")
        for key in ("total_return_pct", "cagr_pct", "annualised_vol_pct", "sharpe", "sortino", "max_drawdown_pct",
                    "win_rate_pct", "profit_factor", "expectancy_pct", "exposure_pct", "turnover_minor",
                    "fees_minor", "benchmark_buy_hold_return_pct", "alpha_vs_benchmark_pct", "out_of_sample"):
            self.assertIn(key, r1, key)
        for guard in ("signal_uses_only_prior_data", "execution_next_day_price", "fees_spread_slippage_applied",
                      "no_shorting", "simulated_prices", "chronological_out_of_sample_split"):
            self.assertIn(guard, r1["bias_guards"])
        status, r2 = self.call("POST", "/api/v1/ai/backtests", {"strategy": "momentum", "symbol": "BTC", "days": 150}, tok=self.viewer)
        self.assertEqual(status, 200)
        for key in ("total_return_pct", "sharpe", "max_drawdown_pct", "trades", "fees_minor"):
            self.assertEqual(r1[key], r2[key], key)

    def test_backtest_strategies_validation_and_runs_listed(self):
        for strategy in backtest.STRATEGIES:
            status, r = self.call("POST", "/api/v1/ai/backtests", {"strategy": strategy, "symbol": "SPY", "days": 90}, tok=self.viewer)
            self.assertEqual(status, 200, strategy)
            self.assertTrue(r["simulated"])
        self.assertEqual(self.call("POST", "/api/v1/ai/backtests", {"strategy": "yolo", "symbol": "SPY"}, tok=self.viewer)[0], 422)
        self.assertEqual(self.call("POST", "/api/v1/ai/backtests", {"strategy": "dca", "symbol": "NOPE"}, tok=self.viewer)[0], 404)
        self.assertEqual(self.call("POST", "/api/v1/ai/backtests", {"strategy": "dca", "symbol": "SPY", "days": 5}, tok=self.viewer)[0], 422)
        status, runs = self.call("GET", "/api/v1/ai/backtests", tok=self.viewer)
        self.assertGreaterEqual(len(runs["backtests"]), 4)


class TestAIModels(ApiTestCase):
    def test_train_challenger_reproducible_and_champion_promotion(self):
        status, m1 = self.call("POST", "/api/v1/ai/experiments", {"symbol": "BTC", "name": "btc-dir", "lookback": 300, "seed": 7}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertEqual(m1["status"], "champion")  # first model for this name auto-promoted
        self.assertTrue(m1["auto_promoted"])
        self.assertEqual(m1["seed"], 7)
        self.assertEqual(len(m1["weights"]), 6)
        self.assertGreater(m1["metrics"]["validation"]["samples"], 0)
        self.assertTrue(m1["metrics"]["simulated"])
        status, m2 = self.call("POST", "/api/v1/ai/experiments", {"symbol": "BTC", "name": "btc-dir", "lookback": 300, "seed": 7}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertEqual(m2["status"], "challenger")
        self.assertEqual(m2["weights"], m1["weights"])  # deterministic training
        self.assertEqual(m2["data_hash"], m1["data_hash"])
        # predictions available after champion exists
        _, a = self.call("GET", "/api/v1/ai/analyze/BTC", tok=self.viewer)
        self.assertIsNotNone(a["prediction"])
        self.assertIn(a["prediction"]["suggested_side"], ("buy", "sell", "hold"))
        # only admin may promote
        self.assertEqual(self.call("POST", "/api/v1/ai/models/%d/promote" % m2["id"], {"reason": "better"}, tok=self.trader)[0], 403)
        status, promoted = self.call("POST", "/api/v1/ai/models/%d/promote" % m2["id"], {"reason": "validation"}, tok=self.admin)
        self.assertEqual(status, 200)
        self.assertEqual(promoted["status"], "champion")
        _, old = self.call("GET", "/api/v1/ai/models/%d" % m1["id"], tok=self.viewer)
        self.assertEqual(old["status"], "archived")
        _, lst = self.call("GET", "/api/v1/ai/models?status=champion", tok=self.viewer)
        self.assertEqual(len(lst["models"]), 1)
        _, audit = self.call("GET", "/api/v1/audit?limit=5", tok=self.viewer)
        self.assertTrue(any(a["action"] == "ai.model_promoted" for a in audit["audit"]))

    def test_training_validation(self):
        self.assertEqual(self.call("POST", "/api/v1/ai/experiments", {"symbol": "NOPE"}, tok=self.trader)[0], 404)
        self.assertEqual(self.call("POST", "/api/v1/ai/experiments", {"symbol": "BTC", "lookback": 10}, tok=self.trader)[0], 422)
        self.assertEqual(self.call("POST", "/api/v1/ai/experiments", {"symbol": "BTC"}, tok=self.viewer)[0], 403)

    def test_training_is_reproducible_in_process(self):
        cs = features.candles(connect(self.db), "BTC", 300)
        closes = [float(c["price_minor"]) for c in cs]
        rows = models.build_dataset(closes)
        w1 = models.train_logistic(rows)
        w2 = models.train_logistic(rows)
        self.assertEqual(w1, w2)


class TestAIProposals(ApiTestCase):
    def _proposal(self, tok=None, **kw):
        body = {"symbol": "BTC", "side": "buy", "mode": "paper", "notional_minor": 5000}
        body.update(kw)
        return self.call("POST", "/api/v1/ai/proposals", body, tok=tok or self.trader)

    def test_ai_proposal_requires_human_approval_and_executes_through_gates(self):
        status, p = self._proposal()
        self.assertEqual(status, 200)
        self.assertEqual(p["status"], "proposed")
        self.assertEqual(p["proposed_by"], "ai")
        self.assertIn("AI proposes only", p["rationale"])
        self.assertIn("risk_preview", p)
        self.assertTrue(p["risk_preview"]["approved"])
        self.assertTrue(p["risk_preview"]["policy_preview"]["approved"])  # paper mode
        self.assertTrue(p["citations"])
        # cannot execute unapproved
        denied, data = self.call("POST", "/api/v1/ai/proposals/%d/execute" % p["id"], {}, tok=self.trader)
        self.assertEqual(denied, 409)
        self.assertEqual(data["error"]["code"], "approval_required")
        # viewer cannot approve
        self.assertEqual(self.call("POST", "/api/v1/ai/proposals/%d/approve" % p["id"], {}, tok=self.viewer)[0], 403)
        status, approved = self.call("POST", "/api/v1/ai/proposals/%d/approve" % p["id"], {}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertEqual(approved["status"], "approved")
        self.assertEqual(approved["approved_by"], TRADER[0])
        status, res = self.call("POST", "/api/v1/ai/proposals/%d/execute" % p["id"], {}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertEqual(res["proposal"]["status"], "executed")
        self.assertEqual(res["order"]["status"], "filled")
        self.assertEqual(res["order"]["proposed_by"], "ai")
        self.assertIn("ai-proposal-%d-approved-by" % p["id"], res["order"]["approval_ref"])
        self.assertEqual(res["order"]["client_order_id"], "ai-proposal-%d" % p["id"])
        # replay is blocked (already executed)
        self.assertEqual(self.call("POST", "/api/v1/ai/proposals/%d/execute" % p["id"], {}, tok=self.trader)[0], 409)

    def test_ai_live_proposal_is_policy_rejected_and_requires_admin_to_execute(self):
        status, p = self._proposal(mode="live")
        self.assertEqual(status, 200)
        self.assertFalse(p["risk_preview"]["policy_preview"]["approved"])
        self.assertIn("live_mode_disabled", p["risk_preview"]["policy_preview"]["reason"])
        self.call("POST", "/api/v1/ai/proposals/%d/approve" % p["id"], {}, tok=self.trader)
        self.assertEqual(self.call("POST", "/api/v1/ai/proposals/%d/execute" % p["id"], {}, tok=self.trader)[0], 403)
        status, res = self.call("POST", "/api/v1/ai/proposals/%d/execute" % p["id"], {}, tok=self.admin)
        self.assertEqual(status, 200)
        self.assertEqual(res["order"]["status"], "policy_rejected")
        self.assertIn("live_mode_disabled", res["order"]["reason"])
        self.assertEqual(res["proposal"]["status"], "failed")

    def test_risk_rejected_proposal_is_previewed_and_fails_honestly_on_execute(self):
        status, p = self._proposal(notional_minor=999999)  # capped to max order limit in qty calc, still within; use sell with no position instead
        status2, p2 = self._proposal(side="sell", symbol="ETH")
        self.assertEqual(status2, 200)
        self.assertFalse(p2["risk_preview"]["approved"])
        self.assertTrue(any("insufficient_position" in r for r in p2["risk_preview"]["reasons"]))
        self.call("POST", "/api/v1/ai/proposals/%d/approve" % p2["id"], {}, tok=self.trader)
        status3, res = self.call("POST", "/api/v1/ai/proposals/%d/execute" % p2["id"], {}, tok=self.trader)
        self.assertEqual(res["order"]["status"], "risk_rejected")
        self.assertEqual(res["proposal"]["status"], "failed")

    def test_ai_proposal_validation_reject_and_roles(self):
        self.assertEqual(self.call("POST", "/api/v1/ai/proposals", {"symbol": "BTC"}, tok=self.viewer)[0], 403)
        self.assertEqual(self.call("POST", "/api/v1/ai/proposals", {"symbol": "NOPE", "mode": "paper"}, tok=self.trader)[0], 404)
        self.assertEqual(self.call("POST", "/api/v1/ai/proposals", {"symbol": "BTC", "mode": "research"}, tok=self.trader)[0], 422)
        self.assertEqual(self.call("POST", "/api/v1/ai/proposals", {"symbol": "BTC", "side": "short"}, tok=self.trader)[0], 422)
        _, p = self._proposal()
        status, rej = self.call("POST", "/api/v1/ai/proposals/%d/reject" % p["id"], {"reason": "no edge"}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertEqual(rej["status"], "rejected")
        self.assertEqual(self.call("POST", "/api/v1/ai/proposals/%d/approve" % p["id"], {}, tok=self.trader)[0], 409)
        _, listing = self.call("GET", "/api/v1/ai/proposals", tok=self.viewer)
        self.assertTrue(any(x["id"] == p["id"] for x in listing["proposals"]))

    def test_ai_cannot_govern(self):
        # the AI engine has no route to change limits, mode or promotion; the existing guards still hold
        self.assertEqual(self.call("PUT", "/api/v1/risk/limits", {"scope": "global", "key": "max_open_orders",
                                                                  "value_minor": 1, "proposed_by": "ai"}, tok=self.admin)[0], 403)
        self.assertEqual(self.call("POST", "/api/v1/system/live-mode", {"enable": True, "confirm": "ENABLE LIVE"}, tok=self.admin)[0], 409)


class TestAIKnowledge(ApiTestCase):
    def test_status_declares_capabilities_and_guardrails(self):
        status, st = self.call("GET", "/api/v1/ai/status", tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertIn("AI proposes only", st["guardrails"])
        self.assertEqual(st["price_source"], "simulated")
        self.assertGreater(st["documents_indexed"], 10)
        self.assertIn("no external LLM / no network calls", st["guardrails"])

    def test_ask_returns_extractive_passages_with_citations(self):
        status, ans = self.call("POST", "/api/v1/ai/ask", {"question": "AI proposes only deterministic risk engine live"}, tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertEqual(ans["method"], "tfidf-extractive")
        self.assertIn("no generative model", ans["answer_summary"])
        self.assertGreaterEqual(len(ans["passages"]), 1)
        self.assertTrue(ans["citations"])
        joined = " ".join(c for c in ans["citations"])
        self.assertTrue("sources/" in joined)
        self.assertEqual(self.call("POST", "/api/v1/ai/ask", {"question": ""}, tok=self.viewer)[0], 422)

    def test_research_note_has_citations_and_hypotheses(self):
        status, r = self.call("GET", "/api/v1/ai/research/BTC", tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertTrue(r["ai_proposes_only"])
        self.assertTrue(r["citations"])
        names = {h["name"] for h in r["hypotheses"]}
        self.assertTrue({"trend_following", "mean_reversion", "dca", "buy_hold"} <= names)


class TestAIHttpSurface(ApiTestCase):
    def test_dashboard_offers_ai_tab(self):
        status, _headers, body = self.app.handle("GET", "/", {}, b"")
        self.assertEqual(status, 200)
        self.assertIn(b'data-tab="ai"', body)
        self.assertIn(b"AI proposal", body)
        status, _headers, js = self.app.handle("GET", "/static/app.js", {}, b"")
        self.assertEqual(status, 200)
        self.assertIn(b"/api/v1/ai/proposals", js)


if __name__ == "__main__":
    unittest.main()
