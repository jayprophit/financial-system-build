"""Daily reconciliation of the internal ledger against a broker statement line set."""

from __future__ import annotations

import json
import threading
from typing import List

from .store_audit import ApiError, audit, iso_now

_LOCK = threading.RLock()


class ReconciliationService:
    """Statement lines describe external cash movements on account 1000 (Broker Cash):
    direction 'inflow' (debit cash) or 'outflow' (credit cash), amount in minor units,
    keyed by the journal reference they correspond to."""

    def __init__(self, conn):
        self.conn = conn

    def _internal_cash_by_ref(self):
        rows = self.conn.execute(
            "SELECT j.ref, COALESCE(SUM(CASE WHEN p.direction='debit' THEN p.amount_minor ELSE -p.amount_minor END),0) AS net "
            "FROM journal_entries j JOIN postings p ON p.entry_id = j.id JOIN accounts a ON a.id = p.account_id "
            "WHERE a.code = '1000' GROUP BY j.id ORDER BY j.id"
        )
        return {r["ref"]: int(r["net"]) for r in rows}

    def reconcile(self, statement_ref: str, lines: List[dict], actor: str, source: str = "manual") -> dict:
        statement_ref = str(statement_ref or "").strip()
        if not statement_ref or len(statement_ref) > 80:
            raise ApiError(422, "invalid_statement_ref", "statement_ref is required (max 80 characters)")
        if not isinstance(lines, list) or not lines:
            raise ApiError(422, "invalid_statement", "statement lines are required")
        if len(lines) > 1000:
            raise ApiError(422, "invalid_statement", "a statement may not exceed 1000 lines")
        statement = {}
        for i, line in enumerate(lines):
            if not isinstance(line, dict):
                raise ApiError(422, "invalid_statement", f"line {i + 1} must be an object")
            ref = str(line.get("ref") or "").strip()
            direction = str(line.get("direction") or "").strip().lower()
            amount = line.get("amount_minor")
            if not ref:
                raise ApiError(422, "invalid_statement", f"line {i + 1}: ref is required")
            if direction not in ("inflow", "outflow"):
                raise ApiError(422, "invalid_statement", f"line {i + 1}: direction must be inflow or outflow")
            if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
                raise ApiError(422, "invalid_statement", f"line {i + 1}: amount_minor must be a positive integer")
            statement[ref] = amount if direction == "inflow" else -amount

        internal = self._internal_cash_by_ref()
        matched, mismatched, missing_internal, missing_external = [], [], [], []
        for ref, ext_net in statement.items():
            if ref in internal:
                if internal[ref] == ext_net:
                    matched.append({"ref": ref, "amount_minor": ext_net})
                else:
                    mismatched.append({"ref": ref, "statement_minor": ext_net, "ledger_minor": internal[ref],
                                       "difference_minor": ext_net - internal[ref]})
            else:
                missing_internal.append({"ref": ref, "statement_minor": ext_net})
        for ref, int_net in internal.items():
            if ref not in statement:
                missing_external.append({"ref": ref, "ledger_minor": int_net})

        stmt_total = sum(statement.values())
        ledger_total = sum(internal.values())
        difference = stmt_total - ledger_total
        clean = not mismatched and not missing_internal and not missing_external
        report = {
            "statement_ref": statement_ref, "source": source, "created_at": iso_now(), "created_by": actor,
            "lines_total": len(statement), "ledger_entries_total": len(internal),
            "matched": matched, "mismatched": mismatched,
            "missing_internal": missing_internal, "missing_external": missing_external,
            "statement_total_minor": stmt_total, "ledger_total_minor": ledger_total,
            "difference_minor": difference, "reconciled": clean,
        }
        with _LOCK:
            cur = self.conn.execute(
                "INSERT INTO reconciliation_runs(statement_ref, source, lines_total, matched, unmatched_internal, "
                "unmatched_external, difference_minor, report_json, created_by, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (statement_ref, source, len(statement), len(matched), len(missing_internal), len(missing_external),
                 difference, json.dumps(report, sort_keys=True), actor, report["created_at"]))
            audit(self.conn, actor,
                  "reconciliation.completed" if clean else "reconciliation.discrepancies",
                  {"reconciliation_id": int(cur.lastrowid), "statement_ref": statement_ref,
                   "matched": len(matched), "mismatched": len(mismatched),
                   "missing_internal": len(missing_internal), "missing_external": len(missing_external),
                   "difference_minor": difference})
            report["reconciliation_id"] = int(cur.lastrowid)
        return report

    def runs(self, limit: int = 50) -> List[dict]:
        rows = self.conn.execute("SELECT * FROM reconciliation_runs ORDER BY id DESC LIMIT ?", (limit,))
        out = []
        for r in rows:
            d = dict(r)
            d["report"] = json.loads(d.pop("report_json") or "{}")
            out.append(d)
        return out
