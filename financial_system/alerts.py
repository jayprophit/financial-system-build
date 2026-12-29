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
    return int(cur.lastrowid)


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
