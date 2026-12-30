"""Minimal dependency-free PDF tear sheet."""
from __future__ import annotations

from .reports import performance_from_snapshots
from .store_audit import iso_now


def _esc(t) -> str:
    return str(t).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def pdf_tearsheet(conn) -> bytes:
    from .portfolio import PortfolioService
    from .risk import RiskEngine
    snap = PortfolioService(conn).snapshot()
    perf = performance_from_snapshots(conn)
    try:
        risk = RiskEngine(conn).risk_status()
    except Exception:  # noqa: BLE001
        risk = {}
    lines = [
        "Financial System Build - Tear Sheet",
        "generated: " + iso_now(),
        "",
        "EQUITY / PORTFOLIO (simulated valuation)",
        "  Equity: %.2f %s (minor %s)" % (snap["equity_minor"] / 100.0, snap["base_currency"], snap["equity_minor"]),
        "  Cash: %s minor   Positions value: %s minor" % (snap["cash_minor"], snap["positions_value_minor"]),
        "  Unrealised P&L: %s minor   Realised P&L: %s minor" % (snap["unrealised_pnl_minor"], snap["realised_pnl_minor"]),
        "",
        "PERFORMANCE (from equity snapshots)",
    ]
    if perf.get("available"):
        lines += [
            "  snapshots: %s   total TWR: %s%%   max drawdown: %s%%" % (perf.get("snapshots"), perf.get("total_return_pct"), perf.get("max_drawdown_pct")),
            "  annualised vol: %s%%   Sharpe: %s" % (perf.get("annualised_vol_pct"), perf.get("sharpe")),
        ]
    else:
        lines.append("  not available yet (record >= 2 equity snapshots)")
    lines += ["", "RISK"]
    for k in ("equity_minor", "peak_equity_minor", "drawdown_pct", "realised_pnl_today_minor", "open_orders", "circuit_breaker", "emergency_stop"):
        if k in risk:
            lines.append("  %s: %s" % (k, risk[k]))
    lines += ["", "POSITIONS"]
    for p in snap.get("positions", [])[:12]:
        lines.append("  %s qty=%s avg=%s value=%s unrealised=%s" % (p["symbol"], p["qty"], p["avg_cost_minor"], p["value_minor"], p["unrealised_pnl_minor"]))
    lines += ["", "NOTE: simulated prices; not financial advice; no guaranteed returns."]
    content = ["BT", "/F1 10 Tf", "48 760 Td", "14 TL"]
    for i, ln in enumerate(lines[:52]):
        if i:
            content.append("T*")
        content.append("(%s) Tj" % _esc(ln[:110]))
    content.append("ET")
    stream = "\n".join(content).encode("latin-1", "replace")
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = b"%PDF-1.4\n"
    offsets = []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += str(i).encode() + b" 0 obj\n" + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 " + str(len(objs) + 1).encode() + b"\n0000000000 65535 f \n"
    for off in offsets:
        out += ("%010d 00000 n \n" % off).encode()
    out += b"trailer\n<< /Size " + str(len(objs) + 1).encode() + b" /Root 1 0 R >>\nstartxref\n" + str(xref).encode() + b"\n%%EOF\n"
    return out
