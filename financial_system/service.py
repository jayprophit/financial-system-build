"""System service: mode, promotion gates, live enablement, emergency stop, terms."""

from __future__ import annotations

import threading
from typing import List

from .alerts import add_alert
from .db import PROMOTION_STAGES
from .store_audit import ApiError, audit, iso_now

_LOCK = threading.RLock()

LIVE_CONFIRM_PHRASE = "ENABLE LIVE"


def _get(conn, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM system_state WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def _set(conn, key: str, value: str) -> None:
    conn.execute("INSERT INTO system_state(key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                 (key, value))


class SystemService:
    def __init__(self, conn):
        self.conn = conn

    def state(self) -> dict:
        gates = [dict(r) for r in self.conn.execute("SELECT stage, position, completed, updated_by, updated_at FROM promotion_gates ORDER BY position")]
        return {
            "mode": _get(self.conn, "mode", "paper"),
            "live_enabled": _get(self.conn, "live_enabled", "false") == "true",
            "emergency_stop": _get(self.conn, "emergency_stop", "false") == "true",
            "halted_reason": _get(self.conn, "halted_reason", ""),
            "promotion_gates": gates,
            "promotion_complete": all(g["completed"] for g in gates),
            "terms_version": _get(self.conn, "terms_version", "0.1-draft"),
            "live_adapter": "not-connected",
            "live_confirm_phrase_required": LIVE_CONFIRM_PHRASE,
            "simulated_data": True,
        }

    def set_mode(self, session: dict, mode: str) -> dict:
        mode = str(mode).strip().lower()
        if mode not in ("research", "paper", "live"):
            raise ApiError(422, "invalid_mode", "mode must be research, paper or live")
        if not session or session.get("role") != "admin":
            raise ApiError(403, "admin_required", "only an administrator may change the trading mode")
        with _LOCK:
            if mode == "live" and _get(self.conn, "live_enabled", "false") != "true":
                raise ApiError(409, "live_mode_disabled", "live mode is disabled; enable it explicitly first")
            if mode == "live" and _get(self.conn, "emergency_stop", "false") == "true":
                raise ApiError(409, "emergency_stop_active", "cannot enter live mode while the emergency stop is active")
            previous = _get(self.conn, "mode", "paper")
            _set(self.conn, "mode", mode)
            audit(self.conn, session["email"], "system.mode_changed", {"previous": previous, "mode": mode})
        return self.state()

    def set_promotion_stage(self, session: dict, stage: str, completed: bool) -> dict:
        stage = str(stage).strip()
        if stage not in PROMOTION_STAGES:
            raise ApiError(422, "invalid_stage", "stage must be one of " + ", ".join(PROMOTION_STAGES))
        if not session or session.get("role") != "admin":
            raise ApiError(403, "admin_required", "only an administrator may change promotion gates")
        with _LOCK:
            prev = self.conn.execute("SELECT completed FROM promotion_gates WHERE stage = ?", (stage,)).fetchone()
            if not prev:
                raise ApiError(404, "stage_not_found", f"stage '{stage}' not found")
            self.conn.execute("UPDATE promotion_gates SET completed = ?, updated_by = ?, updated_at = ? WHERE stage = ?",
                              (1 if completed else 0, session["email"], iso_now(), stage))
            audit(self.conn, session["email"], "system.promotion_stage_changed",
                  {"stage": stage, "previous": bool(prev["completed"]), "completed": bool(completed)})
            if not completed and _get(self.conn, "live_enabled", "false") == "true":
                _set(self.conn, "live_enabled", "false")
                _set(self.conn, "mode", "paper")
                audit(self.conn, session["email"], "system.live_disabled_automatically",
                      {"reason": f"promotion stage '{stage}' re-opened"})
        return self.state()

    def enable_live_mode(self, session: dict, confirm: str) -> dict:
        if not session or session.get("role") != "admin":
            raise ApiError(403, "admin_required", "only an administrator may enable live mode")
        if (confirm or "").strip() != LIVE_CONFIRM_PHRASE:
            raise ApiError(422, "confirmation_required", f"type '{LIVE_CONFIRM_PHRASE}' exactly to enable live mode")
        with _LOCK:
            if _get(self.conn, "emergency_stop", "false") == "true":
                raise ApiError(409, "emergency_stop_active", "cannot enable live mode while the emergency stop is active")
            incomplete: List[str] = [r["stage"] for r in self.conn.execute("SELECT stage, completed FROM promotion_gates ORDER BY position") if not r["completed"]]
            if incomplete:
                raise ApiError(409, "promotion_gates_incomplete", "promotion gates incomplete: " + ", ".join(incomplete))
            _set(self.conn, "live_enabled", "true")
            _set(self.conn, "live_enabled_at", iso_now())
            audit(self.conn, session["email"], "system.live_mode_enabled", {"confirmation": LIVE_CONFIRM_PHRASE})
        return self.state()

    def disable_live_mode(self, session: dict) -> dict:
        if not session or session.get("role") != "admin":
            raise ApiError(403, "admin_required", "only an administrator may disable live mode")
        with _LOCK:
            _set(self.conn, "live_enabled", "false")
            if _get(self.conn, "mode", "paper") == "live":
                _set(self.conn, "mode", "paper")
            audit(self.conn, session["email"], "system.live_mode_disabled", {})
        return self.state()

    def set_emergency_stop(self, session: dict, active: bool, reason: str = "") -> dict:
        if not session or session.get("role") not in ("trader", "admin"):
            raise ApiError(403, "forbidden", "only traders or administrators may operate the emergency stop")
        if not active and session.get("role") != "admin":
            raise ApiError(403, "admin_required", "only an administrator may release the emergency stop")
        with _LOCK:
            previous = _get(self.conn, "emergency_stop", "false") == "true"
            _set(self.conn, "emergency_stop", "true" if active else "false")
            _set(self.conn, "halted_reason", str(reason or "")[:240] if active else "")
            if active:
                # halt: move out of live mode; history, positions and audit remain intact
                _set(self.conn, "mode", "paper")
            audit(self.conn, session["email"], "system.emergency_stop",
                  {"previous": previous, "active": bool(active), "reason": str(reason or "")[:240]})
            if active:
                add_alert(self.conn, "critical", "emergency_stop", f"emergency stop activated: {str(reason or 'no reason')[:160]}")
        return self.state()

    def set_terms(self, session: dict, version: str, disclosures_acknowledged: bool) -> dict:
        if not session or session.get("role") != "admin":
            raise ApiError(403, "admin_required", "only an administrator may change terms version")
        if not disclosures_acknowledged:
            raise ApiError(422, "disclosures_required", "risk disclosures must be acknowledged before recording a terms version")
        version = str(version or "").strip()[:40]
        if not version:
            raise ApiError(422, "invalid_version", "terms version is required")
        _set(self.conn, "terms_version", version)
        audit(self.conn, session["email"], "system.terms_version_set", {"version": version, "disclosures_acknowledged": True})
        return self.state()
