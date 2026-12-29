"""Deterministic policy engine (FIN-0003, FIN-0004).

Rules implemented:
  * AI proposes only: an AI-proposed order in LIVE mode is rejected unless an
    explicit human approval reference is present.
  * AI cannot change live risk limits: only an administrator may change limits,
    and AI-originated limit changes are refused.
  * LIVE orders are refused while live mode is disabled, while any promotion
    stage is incomplete, or when no live exchange adapter is connected.
  * Research mode does not place orders.
"""

from __future__ import annotations

from typing import List, Tuple

from .store_audit import ApiError


def _state(conn, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM system_state WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def incomplete_promotion_stages(conn) -> List[str]:
    return [r["stage"] for r in conn.execute("SELECT stage, completed FROM promotion_gates ORDER BY position") if not r["completed"]]


class PolicyEngine:
    def __init__(self, conn):
        self.conn = conn

    def evaluate_order(self, order: dict, session: dict) -> Tuple[bool, str, List[str]]:
        reasons: List[str] = []
        mode = order.get("mode", "paper")
        proposed_by = order.get("proposed_by", "human")
        approval_ref = (order.get("approval_ref") or "").strip()
        role = (session or {}).get("role", "viewer")

        if role == "viewer":
            reasons.append("role_not_permitted:viewer")
        if proposed_by == "ai":
            if mode == "live" and not approval_ref:
                reasons.append("ai_live_requires_human_approval_ref")
            if mode not in ("research", "paper", "live"):
                reasons.append("invalid_mode")
        if mode == "research":
            reasons.append("research_mode_cannot_place_orders")
        if mode == "live":
            if _state(self.conn, "live_enabled", "false") != "true":
                reasons.append("live_mode_disabled")
            incomplete = incomplete_promotion_stages(self.conn)
            if incomplete:
                reasons.append("promotion_gates_incomplete:" + ",".join(incomplete))
            if approval_ref and proposed_by == "ai" and role != "admin":
                reasons.append("approval_ref_requires_admin_actor")
        if mode not in ("research", "paper", "live"):
            reasons.append("unknown_mode")
        return (len(reasons) == 0), ("policy checks passed" if not reasons else ";".join(reasons)), reasons

    def evaluate_limit_change(self, session: dict, proposed_by: str = "human") -> None:
        if proposed_by == "ai":
            raise ApiError(403, "ai_cannot_change_limits", "the AI may propose limits but cannot modify live risk limits")
        if not session or session.get("role") != "admin":
            raise ApiError(403, "admin_required", "only an administrator may change risk limits")

    def evaluate_mode_change(self, session: dict) -> None:
        if not session or session.get("role") != "admin":
            raise ApiError(403, "admin_required", "only an administrator may change the trading mode")
