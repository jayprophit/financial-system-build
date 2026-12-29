"""Hash-chained audit trail and shared errors/time helpers."""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
from typing import Tuple

from .db import atomic_write


def iso_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def canonical(detail) -> str:
    return json.dumps(detail, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def _hash(prev_hash: str, ts: str, actor: str, action: str, detail: str) -> str:
    return hashlib.sha256(f"{prev_hash}|{ts}|{actor}|{action}|{detail}".encode("utf-8")).hexdigest()


def audit(conn, actor: str, action: str, detail) -> int:
    """Atomically append a chain link, joining an enclosing write if present."""
    with atomic_write(conn):
        detail_text = canonical(detail)
        last = conn.execute("SELECT hash FROM audit_log ORDER BY id DESC LIMIT 1").fetchone()
        prev_hash = last["hash"] if last else "GENESIS"
        ts = iso_now()
        h = _hash(prev_hash, ts, actor, action, detail_text)
        cur = conn.execute(
            "INSERT INTO audit_log(ts, actor, action, detail, prev_hash, hash) VALUES (?,?,?,?,?,?)",
            (ts, actor, action, detail_text, prev_hash, h),
        )
        return int(cur.lastrowid)


def verify_audit_chain(conn) -> Tuple[bool, int, int]:
    """Return (valid, records_checked, first_bad_id or 0)."""
    prev = "GENESIS"
    n = 0
    for row in conn.execute("SELECT id, ts, actor, action, detail, prev_hash, hash FROM audit_log ORDER BY id ASC"):
        n += 1
        if row["prev_hash"] != prev:
            return False, n, row["id"]
        if _hash(prev, row["ts"], row["actor"], row["action"], row["detail"]) != row["hash"]:
            return False, n, row["id"]
        prev = row["hash"]
    return True, n, 0
