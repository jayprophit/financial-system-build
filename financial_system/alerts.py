"""Risk/governance alerts derived from deterministic breaches."""

from __future__ import annotations

from typing import List

from .store_audit import ApiError, audit, iso_now


def add_alert(conn, severity: str, code: str, message: str) -> int:
    if severity not in ("info", "warning", "critical"):
        severity = "info"
    cur = conn.execute(
        "INSERT INTO alerts(ts, severity, code, message) VALUES (?,?,?,?)",
        (iso_now(), severity, str(code)[:80], str(message)[:240]))
    aid = int(cur.lastrowid)
    try:
        from .ws import BUS
        BUS.publish("alert.created", {"alert_id": aid, "severity": severity, "code": code, "message": str(message)[:200]})
    except Exception:  # noqa: BLE001
        pass
    return aid


def list_alerts(conn, limit: int = 100, unacknowledged_only: bool = False) -> List[dict]:
    sql = "SELECT * FROM alerts" + (" WHERE acknowledged = 0" if unacknowledged_only else "") + " ORDER BY id DESC LIMIT ?"
    return [dict(r) for r in conn.execute(sql, (min(max(limit, 1), 500),))]


def acknowledge_alert(conn, session: dict, alert_id: int) -> dict:
    if not session or session.get("role") not in ("trader", "admin"):
        raise ApiError(403, "forbidden", "traders or administrators may acknowledge alerts")
    row = conn.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
    if not row:
        raise ApiError(404, "alert_not_found", f"alert {alert_id} does not exist")
    conn.execute("UPDATE alerts SET acknowledged = 1, acknowledged_by = ?, acknowledged_at = ? WHERE id = ?",
                 (session["email"], iso_now(), alert_id))
    audit(conn, session["email"], "alert.acknowledged", {"alert_id": alert_id, "code": row["code"]})
    return dict(conn.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone())


# ------------------------------------------------------------- alert rules
RULE_KINDS = ("price_above", "price_below", "drawdown_pct_above", "var95_above")


def create_rule(conn, session: dict, name: str, kind: str, symbol: str, threshold) -> dict:
    if not session or session.get("role") not in ("trader", "admin"):
        raise ApiError(403, "forbidden", "traders or administrators may create alert rules")
    name = str(name or "").strip()[:80]
    if len(name) < 2:
        raise ApiError(422, "invalid_name", "rule name must be at least 2 characters")
    kind = str(kind or "").strip()
    if kind not in RULE_KINDS:
        raise ApiError(422, "invalid_kind", "kind must be one of " + ", ".join(RULE_KINDS))
    symbol = str(symbol or "").strip().upper()
    if kind in ("price_above", "price_below", "var95_above"):
        if not symbol or not conn.execute("SELECT 1 FROM instruments WHERE symbol = ?", (symbol,)).fetchone():
            raise ApiError(422, "invalid_symbol", f"a registered symbol is required for {kind}")
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)):
        raise ApiError(422, "invalid_threshold", "threshold must be a number")
    threshold = float(threshold)
    if kind in ("drawdown_pct_above", "var95_above") and threshold <= 0:
        raise ApiError(422, "invalid_threshold", "percentage thresholds must be positive")
    cur = conn.execute(
        "INSERT INTO alert_rules(name, kind, symbol, threshold, enabled, created_by, created_at) VALUES (?,?,?,?,1,?,?)",
        (name, kind, symbol, threshold, session["email"], iso_now()))
    rid = int(cur.lastrowid)
    audit(conn, session["email"], "alert_rule.created", {"rule_id": rid, "kind": kind, "symbol": symbol, "threshold": threshold})
    return get_rule(conn, rid)


def get_rule(conn, rid: int) -> dict:
    row = conn.execute("SELECT * FROM alert_rules WHERE id = ?", (rid,)).fetchone()
    if not row:
        raise ApiError(404, "rule_not_found", f"alert rule {rid} does not exist")
    d = dict(row)
    d["enabled"] = bool(d["enabled"])
    return d


def list_rules(conn) -> List[dict]:
    out = []
    for r in conn.execute("SELECT * FROM alert_rules ORDER BY id"):
        d = dict(r)
        d["enabled"] = bool(d["enabled"])
        out.append(d)
    return out


def delete_rule(conn, session: dict, rid: int) -> dict:
    if not session or session.get("role") not in ("trader", "admin"):
        raise ApiError(403, "forbidden", "traders or administrators may delete alert rules")
    get_rule(conn, rid)
    conn.execute("DELETE FROM alert_rules WHERE id = ?", (rid,))
    audit(conn, session["email"], "alert_rule.deleted", {"rule_id": rid})
    return {"deleted": True, "rule_id": rid}


def evaluate_rules(conn, session: dict) -> dict:
    if not session or session.get("role") not in ("trader", "admin"):
        raise ApiError(403, "forbidden", "traders or administrators may evaluate alert rules")
    from .ai.riskforecast import forecast
    from .marketdata import SimulatedMarketData
    from .risk import RiskEngine
    market = SimulatedMarketData(conn)
    checked, triggered = 0, []
    for rule in list_rules(conn):
        if not rule["enabled"]:
            continue
        checked += 1
        kind, sym, thr = rule["kind"], rule["symbol"], float(rule["threshold"])
        hit, current = False, None
        try:
            if kind == "price_above":
                current = float(market.get_ticker(sym)["price_minor"]); hit = current > thr
            elif kind == "price_below":
                current = float(market.get_ticker(sym)["price_minor"]); hit = current < thr
            elif kind == "drawdown_pct_above":
                current = float(RiskEngine(conn).risk_status()["drawdown_pct"]); hit = current > thr
            elif kind == "var95_above":
                current = float(forecast(conn, sym)["var95_1d_pct"]); hit = current > thr
        except ApiError:
            continue
        if not hit:
            continue
        code = f"rule:{rule['id']}"
        dup = conn.execute("SELECT 1 FROM alerts WHERE code = ? AND acknowledged = 0", (code,)).fetchone()
        if dup:
            continue
        msg = f"{rule['name']}: {kind} {sym or 'portfolio'} threshold {thr} — current {round(current, 4)}"
        alert_id = add_alert(conn, "warning", code, msg[:240])
        conn.execute("UPDATE alert_rules SET last_triggered_at = ? WHERE id = ?", (iso_now(), rule["id"]))
        audit(conn, session["email"], "alert_rule.triggered", {"rule_id": rule["id"], "alert_id": alert_id, "current": round(current, 4)})
        triggered.append({"rule_id": rule["id"], "alert_id": alert_id, "code": code, "current": round(current, 4)})
    return {"checked": checked, "triggered": triggered, "price_source": "simulated"}
