"""UI/UX tests for the 2026/2027 interface system (themeable glass dashboard)."""

import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from test_financial_system import ApiTestCase  # noqa: E402


class TestRichUI(ApiTestCase):
    def _get(self, path):
        status, headers, body = self.app.handle("GET", path, {}, b"")
        return status, headers, body.decode("utf-8", "replace")

    def test_index_is_self_contained_app_shell(self):
        status, headers, html = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn("Financial System Build", html)
        # shell components
        for marker in ['id="loginView"', 'id="appView"', 'id="tabs"', 'id="toasts"', 'id="drawer"',
                       'id="palette"', 'id="paletteInput"', 'id="themeToggle"', 'id="accentSel"',
                       'id="equityChart"', 'id="allocationChart"', 'id="kpiGrid"', 'id="watchlist"', 'id="movers"', 'id="dashRiskGauge"', 'id="activityFeed"', 'class="aurora"', 'class="bento"',
                       'glass', 'data-tab="ai"', 'data-tab="dashboard"', 'aria-label=']:
            self.assertIn(marker, html, marker)
        # no inline script (CSP script-src 'self'), only external app.js
        scripts = re.findall(r"<script([^>]*)>", html)
        self.assertTrue(scripts)
        for attrs in scripts:
            self.assertIn('src="/static/app.js"', attrs)
        self.assertNotIn("<script>", html)
        # self-contained: no external CDN / remote assets
        self.assertNotIn("http://", html)
        self.assertNotIn("https://", html)
        self.assertIn("Content-Security-Policy", headers)
        csp = headers["Content-Security-Policy"]
        self.assertIn("script-src 'self'", csp)
        self.assertNotIn("script-src 'self' 'unsafe-inline'", csp)

    def test_styles_define_theme_system_and_motion_accessibility(self):
        status, headers, css = self._get("/static/styles.css")
        self.assertEqual(status, 200)
        for marker in [":root[data-theme=\"light\"]", ':root[data-accent="cyan"]', "--accent:", "--surface:",
                       "backdrop-filter: blur", ".glass", ".bento", ".card", ".toast", ".palette",
                       ".drawer", ".skeleton", "@media (max-width: 900px)", "@media (max-width: 760px)",
                       "prefers-reduced-motion", ":focus-visible", "prefers-color-scheme"]:
            self.assertIn(marker, css, marker)
        self.assertGreater(len(css), 4000)

    def test_script_implements_theme_palette_toasts_drawer_and_charts(self):
        status, headers, js = self._get("/static/app.js")
        self.assertEqual(status, 200)
        for marker in ["cycleTheme", "applyAccent", "openPalette", "renderPalette", "toast(", "openDrawer",
                       "drawEquityChart", "drawAllocation", "drawRiskGauge", "drawSpark", "renderDashboard", "loadDashboardMarket", "devicePixelRatio", "prefers-color-scheme",
                       "/api/v1/reconciliation", "/api/v1/ai/proposals", "/api/v1/ai/backtests",
                       "/api/v1/risk/protections/evaluate", "/api/v1/auth/mfa/enroll",
                       "metaKey", "Escape", "data-tab"]:
            self.assertIn(marker, js, marker)
        self.assertGreater(len(js), 15000)
        # no inline event handlers embedded in HTML strings of the script (would be blocked by CSP)
        self.assertNotIn("onclick=", js)

    def test_all_views_present_and_wired(self):
        _, _, html = self._get("/")
        for tab in ["dashboard", "ledger", "trading", "risk", "ai", "analytics", "strategies", "governance",
                    "simulator", "audit", "admin"]:
            self.assertIn(f'data-tab="{tab}"', html)
            self.assertRegex(html, rf'class="view[^"]*" data-tab="{tab}"')
        # every element id referenced in the script exists either in HTML or is optional-guarded
        _, _, js = self._get("/static/app.js")
        ids = set(re.findall(r'\$\("([a-zA-Z0-9_]+)"\)', js))
        known_dynamic = {"drawer", "toasts"}
        missing = []
        for i in sorted(ids - known_dynamic):
            if f'id="{i}"' not in html:
                missing.append(i)
        self.assertEqual(missing, [], f"ids used by app.js but missing from index.html: {missing}")

    def test_static_assets_have_security_headers(self):
        for path in ("/", "/static/app.js", "/static/styles.css", "/index.html"):
            status, headers, body = self.app.handle("GET", path, {}, b"")
            self.assertEqual(status, 200, path)
            self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(headers.get("X-Frame-Options"), "DENY")
            self.assertIn("Content-Security-Policy", headers)

    def test_login_flow_still_works_against_new_ui_contract(self):
        # the UI posts exactly these fields to /api/v1/auth/login
        status, data = self.call("POST", "/api/v1/auth/login", {"email": "admin@test.local", "password": "admin-pass-123"})
        self.assertEqual(status, 200)
        self.assertIn("token", data)
        self.assertEqual(data["user"]["role"], "admin")


if __name__ == "__main__":
    unittest.main()
