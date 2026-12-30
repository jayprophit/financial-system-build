"""UK-style Capital Gains Tax computation from filled paper orders.

Rules implemented (simplified but standard structure):
  1. same-day acquisitions are matched first against same-day disposals
  2. disposals are then matched against acquisitions in the following 30 days (bed & breakfast)
  3. the remainder goes to the Section 104 pool (average cost)
Gilts/UK government bonds are exempt; cryptoassets, ETFs and shares are chargeable.
Tax rates/allowance are parameters (defaults 18%/24% and GBP 3,000) - configure per tax year.
"""
from __future__ import annotations
from collections import defaultdict
from .store_audit import ApiError

EXEMPT_CLASSES = {"bond"}


def _class_of(conn, symbol: str) -> str:
    r = conn.execute("SELECT asset_class FROM instruments WHERE symbol = ?", (symbol,)).fetchone()
    return r["asset_class"] if r else "unknown"


def _add_days(date_str: str, days: int) -> str:
    import datetime as _dt
    return (_dt.date.fromisoformat(date_str) + _dt.timedelta(days=days)).isoformat()


def cgt_report(conn, tax_year: str | None = None, allowance_minor: int = 300000,
               basic_rate_pct: float = 18.0, higher_rate_pct: float = 24.0) -> dict:
    orders = [dict(r) for r in conn.execute("SELECT * FROM orders WHERE status='filled' ORDER BY filled_at, id")]

    def parse_year(s):
        if not s:
            return None
        digits = [int(x) for x in s.replace("/", "-").split("-") if x.isdigit()]
        if len(digits) != 2:
            raise ApiError(422, "invalid_tax_year", "tax_year must look like 2026/27")
        start = int(digits[0]); end = start + 1
        return f"{start}-04-06", f"{end}-04-05"

    bounds = parse_year(tax_year)
    if bounds:
        orders = [o for o in orders if o.get("filled_at") and bounds[0] <= o["filled_at"][:10] <= bounds[1]]
    buys = defaultdict(list)
    sells = defaultdict(list)
    for o in orders:
        rec = (o["filled_at"][:10], float(o["filled_qty"] or o["qty"]), float(o["filled_price_minor"]), float(o["fee_minor"] or 0))
        (buys if o["side"] == "buy" else sells)[o["symbol"]].append(rec)
    disposals = []
    total_gain = total_loss = 0.0
    for sym in sorted(sells):
        if _class_of(conn, sym) in EXEMPT_CLASSES:
            continue
        lots = [{"date": d, "qty": q, "price": p, "fee": f, "used": 0.0} for d, q, p, f in buys.get(sym, [])]
        pool = {"qty": 0.0, "cost": 0.0}
        events = [("buy", x["date"], x) for x in lots]
        events += [("sell", d, {"date": d, "qty": q, "price": p, "fee": f}) for d, q, p, f in sells[sym]]
        events.sort(key=lambda e: (e[1], 0 if e[0] == "buy" else 1))
        for kind, date, x in events:
            if kind == "buy":
                pool["qty"] += x["qty"]
                pool["cost"] += x["qty"] * x["price"] + x["fee"]
                continue
            remaining = x["qty"]
            proceeds_total = x["qty"] * x["price"] - x["fee"]
            matched = []
            for lot in lots:
                if lot["date"] == date and lot["qty"] - lot["used"] > 1e-12 and remaining > 1e-12:
                    take = min(remaining, lot["qty"] - lot["used"])
                    cost = take * lot["price"] + lot["fee"] * (take / max(lot["qty"], 1e-12))
                    matched.append(("same_day", date, take, cost)); lot["used"] += take; remaining -= take
            for lot in sorted(lots, key=lambda l: l["date"]):
                if (lot["date"] > date and lot["date"] <= _add_days(date, 30)
                        and lot["qty"] - lot["used"] > 1e-12 and remaining > 1e-12):
                    take = min(remaining, lot["qty"] - lot["used"])
                    cost = take * lot["price"] + lot["fee"] * (take / max(lot["qty"], 1e-12))
                    matched.append(("bed_and_breakfast", lot["date"], take, cost)); lot["used"] += take; remaining -= take
            if remaining > 1e-12 and pool["qty"] > 1e-12:
                take = min(remaining, pool["qty"])
                avg = pool["cost"] / pool["qty"]
                cost = take * avg
                matched.append(("s104_pool", date, take, cost))
                pool["qty"] -= take; pool["cost"] -= cost; remaining -= take
            if remaining > 1e-12:
                disposals.append({"symbol": sym, "date": date, "qty_unmatched": round(remaining, 10),
                                  "note": "no matching acquisition in ledger"})
            cost_total = sum(m[3] for m in matched)
            matched_qty = sum(m[2] for m in matched)
            proceeds = proceeds_total * (matched_qty / x["qty"]) if x["qty"] else 0.0
            gain = proceeds - cost_total
            if matched:
                total_gain += max(gain, 0.0); total_loss += max(-gain, 0.0)
            disposals.append({"symbol": sym, "date": date, "qty": x["qty"],
                              "proceeds_minor": round(proceeds, 2), "cost_minor": round(cost_total, 2),
                              "gain_minor": round(gain, 2),
                              "matches": [{"type": m[0], "date": m[1], "qty": round(m[2], 10),
                                           "cost_minor": round(m[3], 2)} for m in matched]})
    net = total_gain - total_loss
    taxable = max(0.0, net - allowance_minor)
    return {
        "tax_year": tax_year or "all recorded disposals",
        "disposals": disposals,
        "basis": "filled paper orders; fees deducted from proceeds / added to cost",
        "gains_minor": round(total_gain, 2), "losses_minor": round(total_loss, 2),
        "net_gain_minor": round(net, 2),
        "annual_exempt_allowance_minor": allowance_minor,
        "taxable_gain_minor": round(taxable, 2),
        "estimated_tax_basic_rate_minor": round(taxable * basic_rate_pct / 100.0, 2),
        "estimated_tax_higher_rate_minor": round(taxable * higher_rate_pct / 100.0, 2),
        "rates_pct": {"basic": basic_rate_pct, "higher": higher_rate_pct},
        "exempt_asset_classes": sorted(EXEMPT_CLASSES),
        "method": "same-day -> 30-day bed-and-breakfast -> Section 104 pool (average cost); simplified UK-style CGT",
        "disclaimer": "Illustrative calculation on simulated paper trades only - NOT tax advice.",
    }
