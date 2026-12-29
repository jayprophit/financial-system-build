"""Dashboard data tests: equity snapshots, performance metrics, UI wiring."""

import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from test_financial_system import ADMIN, TRADER, VIEWER, ApiTestCase  # noqa: E402

from financial_system.db import connect  # noqa: E402


class TestDashboardBackend(ApiTestCase):
    def _snapshots(self):
        return self.call("GET", "/api/v1/portfolio/snapshots?limit=500", tok=self.viewer)[1]["snapshots"]

    def test_viewer_can_read_risk_limits_for_dashboard(self):
        status, data = self.call("GET", "/api/v1/risk/limits", tok=self.viewer)
        self.assertEqual(status, 200, data)
        self.assertTrue(any(r["key"] == "max_open_orders" for r in data["limits"]))
        self.assertTrue(all(isinstance(r["value_minor"], int) for r in data["limits"]))

    def test_fill_records_equity_snapshot(self):
        before = self._snapshots()
        status, order = self.order(client_order_id="dash-fill-1")
        self.assertEqual(status, 200)
        self.assertEqual(order["status"], "filled")
        snaps = self._snapshots()
        self.assertEqual(len(snaps), len(before) + 1)
        last = snaps[-1]
        self.assertEqual(last["source"], "fill")
        self.assertEqual(set(last.keys()) >= {"id", "ts", "equity_minor", "cash_minor", "positions_value_minor"}, True)
        for key in ("equity_minor", "cash_minor", "positions_value_minor"):
            self.assertIsInstance(last[key], int)

    def test_manual_snapshot_requires_trader_and_is_audited(self):
        self.assertEqual(self.call("POST", "/api/v1/portfolio/snapshot", {}, tok=self.viewer)[0], 403)
        status, snap = self.call("POST", "/api/v1/portfolio/snapshot", {}, tok=self.trader)
        self.assertEqual(status, 200)
        self.assertEqual(snap["source"], "manual")
        self.assertEqual(snap["equity_minor"], 100000)  # opening capital, no trades yet
        _, audit = self.call("GET", "/api/v1/audit?limit=5", tok=self.viewer)
        self.assertTrue(any(a["action"] == "portfolio.snapshot_taken" for a in audit["audit"]))
        snaps = self._snapshots()
        self.assertTrue(any(s["id"] == snap["id"] for s in snaps))

    def test_performance_unavailable_with_less_than_two_snapshots(self):
        status, perf = self.call("GET", "/api/v1/reports/performance", tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertFalse(perf["available"])
        self.assertEqual(perf["snapshots"], 0)
        self.call("POST", "/api/v1/portfolio/snapshot", {}, tok=self.trader)
        _, perf = self.call("GET", "/api/v1/reports/performance", tok=self.viewer)
        self.assertFalse(perf["available"])
        self.assertEqual(perf["snapshots"], 1)

    def test_performance_metrics_twr_drawdown_and_series(self):
        for _ in range(4):
            self.call("POST", "/api/v1/portfolio/snapshot", {}, tok=self.trader)
        conn = connect(self.db)
        rows = conn.execute("SELECT id FROM equity_snapshots ORDER BY id").fetchall()
        # equity curve: 100000 -> 110000 (+10%) -> 99000 (-10% from 110k) -> 103950 (+5%)
        for row, eq in zip(rows, (100000, 110000, 99000, 103950)):
            conn.execute("UPDATE equity_snapshots SET equity_minor = ?, ts = ? WHERE id = ?",
                         (eq, "2026-12-29T00:00:0%dZ" % row["id"], row["id"]))
        conn.close()
        status, perf = self.call("GET", "/api/v1/reports/performance", tok=self.viewer)
        self.assertEqual(status, 200)
        self.assertTrue(perf["available"])
        self.assertEqual(perf["snapshots"], 4)
        # TWR = 1.10 * 0.90 * 1.05 - 1 = 0.0395 -> 3.95%
        self.assertAlmostEqual(perf["total_return_pct"], 3.95, delta=0.01)
        # max drawdown from peak 110000 to 99000 = 10%
        self.assertAlmostEqual(perf["max_drawdown_pct"], 10.0, delta=0.01)
        self.assertEqual(perf["first_equity_minor"], 100000)
        self.assertEqual(perf["last_equity_minor"], 103950)
        self.assertEqual(len(perf["series"]), 4)
        self.assertIn("time-weighted", perf["method"])
        self.assertTrue(perf["simulated_valuation"])

    def test_dashboard_endpoints_require_auth(self):
        for path in ("/api/v1/portfolio/snapshots", "/api/v1/reports/performance"):
            self.assertEqual(self.call("GET", path)[0], 401)


class TestDashboardUI(unittest.TestCase):
    def test_dashboard_widgets_and_controller(self):
        from financial_system.api import App
        import tempfile, shutil
        tmp = tempfile.mkdtemp(prefix="fs-dash-")
        try:
            app = App(os.path.join(tmp, "d.db"))
            _, _h, html_b = app.handle("GET", "/", {}, b"")
            _, _h, js_b = app.handle("GET", "/static/app.js", {}, b"")
            _, _h, css_b = app.handle("GET", "/static/styles.css", {}, b"")
            html, js, css = html_b.decode(), js_b.decode(), css_b.decode()
            for marker in ['id="kpiGrid"', 'id="equityChart"', 'id="equityRange"', 'id="equitySourceTag"',
                           'id="equityMeta"', 'id="dashRiskGauge"', 'id="dashRiskGaugeLabel"', 'id="dashLimitBars"',
                           'id="dashBreakerTag"', 'id="dashAiSym"', 'id="dashAiBody"', 'id="dashAiGo"',
                           'id="dashAiPropose"', 'id="watchlist"', 'id="watchSym"', 'id="watchAddBtn"',
                           'id="movers"', 'id="positionsTable"', 'id="dashAlerts"', 'id="activityFeed"',
                           'id="snapshotBtn"', 'id="autoRefreshSel"', 'id="lastRefresh"', 'id="dashGreeting"',
                           'class="dash-hero', 'class="kpi-grid"']:
                self.assertIn(marker, html, marker)
            for marker in ["renderDashboard", "loadDashboardMarket", "renderDashAi", "drawEquityChart",
                           "drawRiskGauge", "drawSpark", "startAutoRefresh", "fs_watchlist", "fs_autorefresh",
                           "/api/v1/portfolio/snapshot", "/api/v1/portfolio/snapshots", "/api/v1/reports/performance",
                           "dashAiPropose", "emergency-stop"]:
                self.assertIn(marker, js, marker)
            for marker in [".kpi-grid", ".kpi", ".dash-hero", ".gauge-wrap", ".bar-track", ".watch-row",
                           ".feed-item", ".prob-fill"]:
                self.assertIn(marker, css, marker)
            # dashboard should not call external resources
            self.assertNotIn("https://", html)
            self.assertNotIn("http://", html)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
