"""Real Chromium, disposable local PAPER database and read-only viewer traffic."""
from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect
from financial_system.api import make_server
from financial_system.db import connect
from financial_system.risk import RiskEngine

CASES = (
    ("desktop-fresh", 1440, 900, None, ["BTC", "ETH", "SPY"]),
    ("tablet-malformed", 820, 1180, "{bad", ["BTC", "ETH", "SPY"]),
    ("phone-saved", 390, 844, '["ETH"]', ["ETH"]),
)


def settlement_state(db):
    with sqlite3.connect(db) as conn:
        return {
            table: conn.execute(f"SELECT * FROM {table} ORDER BY rowid").fetchall()
            for table in ("orders", "positions", "journal_entries", "postings", "system_state")
        }


def exercise(browser, origin, case):
    name, width, height, saved, watchlist = case
    context = browser.new_context(
        viewport={"width": width, "height": height},
        is_mobile=name.startswith("phone"), has_touch=name.startswith(("phone", "tablet")),
        service_workers="block",
    )
    errors, prohibited, response_errors = [], [], []
    seen = set()

    def route_request(route):
        req = route.request
        target = urlsplit(req.url)
        path = target.path
        if f"{target.scheme}://{target.netloc}" != origin or (
            req.method != "GET" and not (req.method == "POST" and path == "/api/v1/auth/login")
        ):
            prohibited.append((req.method, req.url))
            route.abort()
            return
        seen.add((req.method, path))
        route.continue_()

    context.route("**/*", route_request)
    if saved is not None:
        context.add_init_script(f"localStorage.setItem('fs_watchlist', {json.dumps(saved)});")
    page = context.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("response", lambda r: response_errors.append((r.status, r.url))
            if r.status >= 400 and "/api/v1/" in r.url else None)
    try:
        page.goto(origin, wait_until="load")
        expect(page.locator("#loginView")).to_be_visible()
        page.locator("#email").fill("viewer@example.test")
        page.locator("#password").fill("viewer-pass-123")
        page.locator("#loginBtn").click()
        expect(page.locator("#appView")).to_be_visible(timeout=15000)
        expect(page.locator("#bMode")).to_have_text("mode: paper", timeout=20000)
        expect(page.locator("#bLive")).to_have_text("live: disabled")
        expect(page.locator("#healthPanel")).to_contain_text("not-connected")
        expect(page.locator("#healthPanel")).to_contain_text("simulated")
        expect(page.locator("#kpiGrid .kpi")).to_have_count(6)
        expect(page.locator("#watchlist .watch-row")).to_have_count(len(watchlist), timeout=20000)
        assert page.locator("#watchlist .watch-row").evaluate_all(
            "(rows) => rows.map(r => r.dataset.watch)"
        ) == watchlist
        expect(page.locator("#dashAiBody .skeleton")).to_have_count(0, timeout=20000)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
        assert page.locator("#bUser").inner_text().endswith(" · viewer")
        assert ("POST", "/api/v1/auth/login") in seen
        assert ("GET", "/api/v1/portfolio") in seen
        assert not errors, errors
        assert not prohibited, prohibited
        assert not response_errors, response_errors
        print(json.dumps({"case": name, "viewport": [width, height],
                          "watchlist": watchlist, "paper": True, "live_disabled": True,
                          "nonlocal_or_mutating_requests": len(prohibited),
                          "page_errors": len(errors), "api_errors": len(response_errors)}), flush=True)
    finally:
        context.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--chromium", help="Path to an installed Chromium/Chrome executable")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="financial-paper-browser-") as tmp:
        db = str(Path(tmp) / "demo.db")
        subprocess.run([sys.executable, "-m", "financial_system", "seed-demo", "--db", db], check=True)
        # The dashboard risk GET records a peak valuation; prime this known demo
        # baseline so only the intended auth session/audit changes are expected.
        conn = connect(db)
        try:
            RiskEngine(conn).risk_status()
        finally:
            conn.close()
        before = settlement_state(db)
        assert not before["orders"] and not before["positions"]
        server = make_server(db, host="127.0.0.1", port=0)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        origin = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            with sync_playwright() as playwright:
                kwargs = {"executable_path": args.chromium} if args.chromium else {}
                browser = playwright.chromium.launch(headless=True, **kwargs)
                try:
                    print("Chromium version:", browser.version, flush=True)
                    for case in CASES:
                        exercise(browser, origin, case)
                finally:
                    browser.close()
            assert settlement_state(db) == before, "dashboard browser qualification mutated settlement state"
            print("PASS: 3 real-browser paper dashboard cases; no settlement state change.", flush=True)
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=5)


if __name__ == "__main__":
    main()
