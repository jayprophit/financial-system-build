"""Guided demo tour through the whole platform using the in-process API (no server needed).

Runs on a temporary database with simulated data:
refresh → journal → order → AI proposal (human approval) → snapshot → performance →
CGT → PDF tear sheet → alert rule evaluate → tearsheet bytes. Safe, deterministic, offline.
Run: python3 scripts/demo_tour.py
"""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from financial_system.api import App, create_admin  # noqa: E402

ADMIN = ("admin@tour.test", "admin-pass-123")


def main():
    tmp = tempfile.mkdtemp(prefix="fs-tour-")
    db = os.path.join(tmp, "tour.db")
    app = App(db)
    create_admin(db, *ADMIN)

    def call(method, path, body=None, tok=None):
        headers = {"Authorization": "Bearer " + tok} if tok else {}
        st, _h, raw = app.handle(method, path, headers, json.dumps(body).encode() if body is not None else b"", remote="127.0.0.1")
        try:
            return st, json.loads(raw)
        except Exception:  # noqa: BLE001
            return st, raw

    st, login = call("POST", "/api/v1/auth/login", {"email": ADMIN[0], "password": ADMIN[1]})
    tok = login["token"]
    print("1. login:", st, login["user"]["role"])
    st, _ = call("POST", "/api/v1/journal-entries", {"ref": "tour-open", "description": "Tour opening deposit", "lines": [
        {"account_code": "1000", "direction": "debit", "amount_minor": 100000},
        {"account_code": "2000", "direction": "credit", "amount_minor": 100000}]}, tok)
    print("2. journal posted:", st)
    st, order = call("POST", "/api/v1/orders", {"client_order_id": "tour-buy", "symbol": "BTC", "side": "buy", "qty": 0.001, "mode": "paper"}, tok)
    print("3. paper order:", st, order.get("status"))
    st, prop = call("POST", "/api/v1/ai/proposals", {"symbol": "BTC", "side": "buy", "mode": "paper", "notional_minor": 2000}, tok)
    print("4. AI proposal (proposes only):", st, prop.get("status"), "| risk preview:", prop.get("risk_preview", {}).get("approved"))
    call("POST", "/api/v1/ai/proposals/%d/approve" % prop["id"], {}, tok)
    st, exe = call("POST", "/api/v1/ai/proposals/%d/execute" % prop["id"], {}, tok)
    print("5. human-approved AI execution:", st, exe.get("proposal", {}).get("status"), "| order:", exe.get("order", {}).get("status"))
    st, snap = call("POST", "/api/v1/portfolio/snapshot", {}, tok)
    print("6. manual snapshot:", st, "equity", snap.get("equity_minor"))
    st, perf = call("GET", "/api/v1/reports/performance", tok=tok)
    print("7. performance:", st, "available" if perf.get("available") else "unavailable", "| snapshots:", perf.get("snapshots"))
    st, cgt = call("GET", "/api/v1/reports/cgt", tok=tok)
    print("8. CGT report:", st, "| disposals:", len(cgt.get("disposals", [])))
    st, rule = call("POST", "/api/v1/alert-rules", {"name": "tour rule", "kind": "price_above", "symbol": "BTC", "threshold": 1}, tok)
    st, ev = call("POST", "/api/v1/alert-rules/evaluate", {}, tok)
    print("9. alert rule triggered:", len(ev.get("triggered", [])))
    st, _h, pdf = app.handle("GET", "/api/v1/reports/tearsheet.pdf", {"Authorization": "Bearer " + tok}, b"", remote="127.0.0.1")
    print("10. PDF tear sheet bytes:", len(pdf), "| valid header:", pdf.startswith(b"%PDF-1.4"))
    st, verify = call("GET", "/api/v1/audit/verify", tok=tok)
    print("11. audit chain valid:", verify.get("valid"), "| records:", verify.get("records_checked"))
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)
    print("tour complete (all data simulated; not financial advice)")


if __name__ == "__main__":
    main()
