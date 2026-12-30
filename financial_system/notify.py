"""Notifications, signed webhooks and optional external channels.

- in-app notifications table + API
- webhook subscriptions with HMAC-SHA256 signatures and a delivery outbox
  (dispatch performs real HTTP POSTs with urllib; tests use a loopback receiver)
- optional email (SMTP, enabled by env SMTP_HOST/SMTP_PORT/SMTP_FROM) and
  Telegram (enabled by env FIN_TELEGRAM_TOKEN / FIN_TELEGRAM_CHAT_ID)
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import smtplib
import threading
import urllib.request
from email.message import EmailMessage

from .store_audit import ApiError, audit, iso_now

_LOCK = threading.RLock()


def sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


# ----------------------------------------------------------------- in-app
def notify(conn, user_email: str, title: str, body: str = "", severity: str = "info") -> int:
    if severity not in ("info", "warning", "critical"):
        severity = "info"
    with _LOCK:
        cur = conn.execute("INSERT INTO notifications(ts, user_email, severity, title, body, read) VALUES (?,?,?,?,?,0)",
                           (iso_now(), user_email, severity, str(title)[:160], str(body)[:500]))
        return int(cur.lastrowid)


def list_notifications(conn, session: dict, limit: int = 50, unread_only: bool = False) -> list:
    sql = "SELECT * FROM notifications WHERE user_email = ?"
    args = [session["email"]]
    if unread_only:
        sql += " AND read = 0"
    sql += " ORDER BY id DESC LIMIT ?"
    args.append(max(1, min(int(limit), 200)))
    out = []
    for r in conn.execute(sql, args):
        d = dict(r); d["read"] = bool(d["read"]); out.append(d)
    return out


def mark_read(conn, session: dict, nid: int | None = None) -> dict:
    if nid is None:
        cur = conn.execute("UPDATE notifications SET read = 1 WHERE user_email = ? AND read = 0", (session["email"],))
    else:
        cur = conn.execute("UPDATE notifications SET read = 1 WHERE id = ? AND user_email = ?", (nid, session["email"]))
    return {"updated": cur.rowcount}


# ---------------------------------------------------------------- webhooks
def create_webhook(conn, session: dict, url: str, events: str = "*", secret: str | None = None) -> dict:
    if not session or session.get("role") not in ("trader", "admin"):
        raise ApiError(403, "forbidden", "traders or administrators may manage webhooks")
    url = str(url or "").strip()
    if not (url.startswith("http://") or url.startswith("https://")) or len(url) > 500:
        raise ApiError(422, "invalid_url", "webhook url must start with http:// or https://")
    secret = str(secret or os.environ.get("FIN_WEBHOOK_SECRET") or ("whsec_" + os.urandom(16).hex()))[:128]
    events = str(events or "*")[:200]
    cur = conn.execute("INSERT INTO webhooks(url, secret, events, enabled, created_by, created_at) VALUES (?,?,?,1,?,?)",
                       (url, secret, events, session["email"], iso_now()))
    wid = int(cur.lastrowid)
    audit(conn, session["email"], "webhook.created", {"webhook_id": wid, "url": url, "events": events})
    return {"id": wid, "url": url, "events": events, "secret": secret, "note": "secret shown once at creation"}


def list_webhooks(conn) -> list:
    return [{"id": r["id"], "url": r["url"], "events": r["events"], "enabled": bool(r["enabled"]), "created_by": r["created_by"], "created_at": r["created_at"]}
            for r in conn.execute("SELECT * FROM webhooks ORDER BY id")]


def delete_webhook(conn, session: dict, wid: int) -> dict:
    if not session or session.get("role") not in ("trader", "admin"):
        raise ApiError(403, "forbidden", "traders or administrators may manage webhooks")
    if not conn.execute("SELECT 1 FROM webhooks WHERE id = ?", (wid,)).fetchone():
        raise ApiError(404, "webhook_not_found", f"webhook {wid} does not exist")
    conn.execute("DELETE FROM webhooks WHERE id = ?", (wid,))
    audit(conn, session["email"], "webhook.deleted", {"webhook_id": wid})
    return {"deleted": True, "webhook_id": wid}


def emit_event(conn, event: str, payload: dict) -> dict:
    """Record an event in the outbox (no network I/O here)."""
    body = json.dumps({"event": event, "ts": iso_now(), "data": payload}, sort_keys=True, default=str)
    cur = conn.execute("INSERT INTO webhook_outbox(ts, event, payload_json, status) VALUES (?,?,?, 'pending')",
                       (iso_now(), str(event)[:80], body))
    return {"outbox_id": int(cur.lastrowid), "event": event}


def _matches(pattern: str, event: str) -> bool:
    pats = [p.strip() for p in pattern.split(",") if p.strip()]
    for p in pats:
        if p == "*" or p == event:
            return True
        if p.endswith(".*") and event.startswith(p[:-1]):
            return True
    return False


def dispatch_outbox(conn, session: dict, timeout: float = 5.0) -> dict:
    if not session or session.get("role") not in ("trader", "admin"):
        raise ApiError(403, "forbidden", "traders or administrators may dispatch webhooks")
    hooks = [dict(r) for r in conn.execute("SELECT * FROM webhooks WHERE enabled = 1")]
    rows = [dict(r) for r in conn.execute("SELECT * FROM webhook_outbox WHERE status = 'pending' ORDER BY id LIMIT 100")]
    delivered = failed = 0
    for row in rows:
        body = row["payload_json"].encode("utf-8")
        targets = [h for h in hooks if _matches(h["events"], row["event"])]
        if not targets:
            conn.execute("UPDATE webhook_outbox SET status='failed', last_error=?, attempts = attempts + 1 WHERE id = ?",
                         ("no matching webhook subscriber", row["id"]))
            failed += 1
            continue
        row_failed = None
        for h in targets:
            req = urllib.request.Request(h["url"], data=body, method="POST", headers={
                "Content-Type": "application/json", "User-Agent": "financial-system-build/webhook",
                "X-Financial-Event": row["event"], "X-Financial-Signature": sign(h["secret"], body)})
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    if not (200 <= resp.status < 300):
                        row_failed = f"HTTP {resp.status}"
            except Exception as exc:  # noqa: BLE001
                row_failed = str(exc)[:160]
        conn.execute("UPDATE webhook_outbox SET attempts = attempts + 1, status=?, last_error=?, delivered_at=? WHERE id = ?",
                     ("failed" if row_failed else "delivered", row_failed, None if row_failed else iso_now(), row["id"]))
        if row_failed:
            failed += 1
        else:
            delivered += 1
    audit(conn, session["email"], "webhook.dispatched", {"delivered": delivered, "failed": failed})
    return {"pending_seen": len(rows), "delivered": delivered, "failed": failed}


def outbox(conn, limit: int = 50) -> list:
    return [dict(r) for r in conn.execute("SELECT * FROM webhook_outbox ORDER BY id DESC LIMIT ?", (min(max(limit, 1), 200),))]


# -------------------------------------------------------------- channels
def send_email(to_addr: str, subject: str, body: str, timeout: float = 5.0) -> dict:
    """Optional SMTP channel; enabled only when SMTP_HOST is configured."""
    host = os.environ.get("SMTP_HOST")
    if not host:
        return {"sent": False, "channel": "email", "reason": "SMTP_HOST not configured"}
    port = int(os.environ.get("SMTP_PORT", "25"))
    sender = os.environ.get("SMTP_FROM", "financial-system@localhost")
    msg = EmailMessage()
    msg["Subject"] = subject[:160]
    msg["From"] = sender
    msg["To"] = to_addr
    msg.set_content(body[:2000])
    try:
        with smtplib.SMTP(host, port, timeout=timeout) as smtp:
            user = os.environ.get("SMTP_USER")
            if user:
                smtp.login(user, os.environ.get("SMTP_PASSWORD", ""))
            smtp.send_message(msg)
        return {"sent": True, "channel": "email", "to": to_addr}
    except Exception as exc:  # noqa: BLE001
        return {"sent": False, "channel": "email", "error": str(exc)[:160]}


def send_telegram(text: str, timeout: float = 5.0, base_url: str | None = None) -> dict:
    token = os.environ.get("FIN_TELEGRAM_TOKEN")
    chat = os.environ.get("FIN_TELEGRAM_CHAT_ID")
    if not (token and chat):
        return {"sent": False, "channel": "telegram", "reason": "FIN_TELEGRAM_TOKEN / FIN_TELEGRAM_CHAT_ID not configured"}
    base = base_url or os.environ.get("FIN_TELEGRAM_BASE_URL", "https://api.telegram.org")
    data = json.dumps({"chat_id": chat, "text": text[:4000]}).encode()
    req = urllib.request.Request(base.rstrip("/") + "/bot" + token + "/sendMessage", data=data, method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return {"sent": 200 <= resp.status < 300, "channel": "telegram", "status": resp.status}
    except Exception as exc:  # noqa: BLE001
        return {"sent": False, "channel": "telegram", "error": str(exc)[:160]}
