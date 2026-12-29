"""Double-entry, multi-currency ledger service (FIN-0001).

Invariants enforced on every write:
  * at least two postings, positive integer minor-unit amounts
  * debits == credits for EACH currency
  * idempotent by reference: same ref + same payload -> original entry;
    same ref + different payload -> 409
  * posted entries are immutable; correction is by a single linked reversal
"""

from __future__ import annotations

import json
import threading
from typing import Dict, List

from .db import atomic_write
from .store_audit import ApiError, audit, iso_now

_LOCK = threading.RLock()


def _payload_signature(description: str, lines: List[dict]) -> str:
    canon = sorted(
        (str(l.get("account_code", "")).strip(), str(l.get("direction", "")).strip().lower(), int(l.get("amount_minor", 0)))
        for l in lines
    )
    return json.dumps({"d": description.strip(), "l": canon}, separators=(",", ":"), sort_keys=True)


class LedgerService:
    def __init__(self, conn):
        self.conn = conn

    # ------------------------------------------------------------------ reads
    def account(self, code: str) -> dict:
        row = self.conn.execute("SELECT * FROM accounts WHERE code = ?", (str(code),)).fetchone()
        if not row:
            raise ApiError(404, "account_not_found", f"account '{code}' does not exist")
        return dict(row)

    def list_accounts(self) -> List[dict]:
        return [dict(r) for r in self.conn.execute("SELECT * FROM accounts ORDER BY code")]

    def create_account(self, code: str, name: str, atype: str, currency: str, actor: str) -> dict:
        code = str(code or "").strip()
        if not code or len(code) > 24:
            raise ApiError(422, "invalid_account", "account code is required (max 24 characters)")
        if atype not in ("asset", "liability", "equity", "income", "expense"):
            raise ApiError(422, "invalid_account_type", "type must be asset, liability, equity, income or expense")
        currency = str(currency or "GBP").upper()[:8]
        with _LOCK:
            try:
                self.conn.execute(
                    "INSERT INTO accounts(code, name, type, currency, created_at) VALUES (?,?,?,?,?)",
                    (code, str(name or code)[:120], atype, currency, iso_now()),
                )
            except Exception as exc:
                raise ApiError(409, "account_exists", f"account '{code}' already exists") from exc
            audit(self.conn, actor, "ledger.account_created", {"code": code, "type": atype, "currency": currency})
        return self.account(code)

    def get_entry(self, entry_id: int) -> dict:
        row = self.conn.execute("SELECT * FROM journal_entries WHERE id = ?", (entry_id,)).fetchone()
        if not row:
            raise ApiError(404, "entry_not_found", f"journal entry {entry_id} does not exist")
        entry = dict(row)
        entry["postings"] = [
            dict(p) for p in self.conn.execute(
                "SELECT p.id, a.code AS account_code, a.name AS account_name, a.type AS account_type, "
                "p.direction, p.amount_minor, p.currency FROM postings p JOIN accounts a ON a.id = p.account_id "
                "WHERE p.entry_id = ? ORDER BY p.id", (entry_id,))
        ]
        return entry

    def list_entries(self, limit: int = 100) -> List[dict]:
        ids = [r["id"] for r in self.conn.execute("SELECT id FROM journal_entries ORDER BY id DESC LIMIT ?", (limit,))]
        return [self.get_entry(i) for i in ids]

    # ----------------------------------------------------------------- writes
    def post_entry(self, ref: str, description: str, lines: List[dict], actor: str) -> dict:
        ref = str(ref or "").strip()
        description = str(description or "").strip()
        if not ref or len(ref) > 80:
            raise ApiError(422, "invalid_reference", "an idempotency reference is required (max 80 characters)")
        if not description or len(description) > 240:
            raise ApiError(422, "invalid_description", "a description is required (max 240 characters)")
        if not isinstance(lines, list) or len(lines) < 2:
            raise ApiError(422, "invalid_entry", "a journal entry needs at least two postings")
        if len(lines) > 100:
            raise ApiError(422, "invalid_entry", "a journal entry may not exceed 100 postings")

        resolved = []
        for i, line in enumerate(lines):
            if not isinstance(line, dict):
                raise ApiError(422, "invalid_entry", f"posting {i + 1} must be an object")
            code = str(line.get("account_code", "")).strip()
            direction = str(line.get("direction", "")).strip().lower()
            if direction not in ("debit", "credit"):
                raise ApiError(422, "invalid_direction", f"posting {i + 1}: direction must be debit or credit")
            amount = line.get("amount_minor")
            if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
                raise ApiError(422, "invalid_amount", f"posting {i + 1}: amount_minor must be a positive integer")
            acct = self.conn.execute("SELECT * FROM accounts WHERE code = ?", (code,)).fetchone()
            if not acct:
                raise ApiError(422, "unknown_account", f"posting {i + 1}: account '{code}' does not exist")
            resolved.append((dict(acct), direction, amount))

        totals: Dict[str, Dict[str, int]] = {}
        for acct, direction, amount in resolved:
            ccy = acct["currency"]
            t = totals.setdefault(ccy, {"debit": 0, "credit": 0})
            t[direction] += amount
        for ccy, t in totals.items():
            if t["debit"] != t["credit"]:
                raise ApiError(422, "unbalanced_entry",
                               f"entry is unbalanced for {ccy}: debits {t['debit']} != credits {t['credit']}")

        signature = _payload_signature(description, lines)
        # SQLite's write lock serializes the reference lookup and insert across
        # connections. When called by a paper order, the savepoint leaves the
        # enclosing order/position/audit transaction uncommitted.
        with atomic_write(self.conn):
            existing = self.conn.execute("SELECT * FROM journal_entries WHERE ref = ?", (ref,)).fetchone()
            if existing:
                cur = self.get_entry(existing["id"])
                cur_sig = _payload_signature(cur["description"], cur["postings"])
                if cur["description"] != description or cur_sig != signature:
                    raise ApiError(409, "reference_conflict", "reference already used with a different payload")
                return cur

            cur = self.conn.execute(
                "INSERT INTO journal_entries(ref, description, created_by, created_at, status) VALUES (?,?,?,?,'posted')",
                (ref, description, actor, iso_now()),
            )
            entry_id = int(cur.lastrowid)
            for acct, direction, amount in resolved:
                self.conn.execute(
                    "INSERT INTO postings(entry_id, account_id, direction, amount_minor, currency) VALUES (?,?,?,?,?)",
                    (entry_id, acct["id"], direction, amount, acct["currency"]),
                )
            audit(self.conn, actor, "ledger.entry_posted",
                  {"entry_id": entry_id, "ref": ref, "postings": len(resolved)})
        return self.get_entry(entry_id)

    def reverse_entry(self, entry_id: int, ref: str, reason: str, actor: str) -> dict:
        ref = str(ref or "").strip()
        if not ref:
            raise ApiError(422, "invalid_reference", "a reversal reference is required")
        with _LOCK:
            orig = self.get_entry(entry_id)
            if orig["status"] == "reversed":
                raise ApiError(409, "already_reversed", "this entry has already been reversed")
            if orig.get("reverses_id"):
                raise ApiError(409, "cannot_reverse_reversal", "a reversal entry cannot itself be reversed")
            if self.conn.execute("SELECT 1 FROM journal_entries WHERE ref = ?", (ref,)).fetchone():
                raise ApiError(409, "reference_conflict", "reversal reference already exists")
            lines = [
                {"account_code": p["account_code"],
                 "direction": "credit" if p["direction"] == "debit" else "debit",
                 "amount_minor": p["amount_minor"]}
                for p in orig["postings"]
            ]
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                cur = self.conn.execute(
                    "INSERT INTO journal_entries(ref, description, created_by, created_at, reverses_id, status) VALUES (?,?,?,?,?,'posted')",
                    (ref, f"Reversal of entry {entry_id}: {reason or 'no reason given'}"[:240], actor, iso_now(), entry_id),
                )
                rev_id = int(cur.lastrowid)
                for p in orig["postings"]:
                    acct = self.conn.execute("SELECT id, currency FROM accounts WHERE code = ?", (p["account_code"],)).fetchone()
                    self.conn.execute(
                        "INSERT INTO postings(entry_id, account_id, direction, amount_minor, currency) VALUES (?,?,?,?,?)",
                        (rev_id, acct["id"], "credit" if p["direction"] == "debit" else "debit", p["amount_minor"], acct["currency"]),
                    )
                self.conn.execute("UPDATE journal_entries SET status = 'reversed', reversed_by = ? WHERE id = ?", (rev_id, entry_id))
                audit(self.conn, actor, "ledger.entry_reversed", {"entry_id": entry_id, "reversal_id": rev_id, "reason": reason})
                self.conn.execute("COMMIT")
            except Exception:
                self.conn.execute("ROLLBACK")
                raise
        return self.get_entry(rev_id)

    # --------------------------------------------------------------- reports
    def balances(self) -> List[dict]:
        rows = self.conn.execute(
            "SELECT a.code, a.name, a.type, a.currency, "
            "COALESCE(SUM(CASE WHEN p.direction='debit' THEN p.amount_minor ELSE 0 END),0) AS debits, "
            "COALESCE(SUM(CASE WHEN p.direction='credit' THEN p.amount_minor ELSE 0 END),0) AS credits "
            "FROM accounts a LEFT JOIN postings p ON p.account_id = a.id "
            "GROUP BY a.id ORDER BY a.code"
        )
        out = []
        for r in rows:
            d = dict(r)
            # natural balance: debit-normal for asset/expense, credit-normal otherwise
            sign = 1 if d["type"] in ("asset", "expense") else -1
            d["balance_minor"] = sign * (d["debits"] - d["credits"])
            out.append(d)
        return out

    def trial_balance(self) -> dict:
        rows = self.conn.execute(
            "SELECT currency, "
            "SUM(CASE WHEN direction='debit' THEN amount_minor ELSE 0 END) AS debits, "
            "SUM(CASE WHEN direction='credit' THEN amount_minor ELSE 0 END) AS credits "
            "FROM postings GROUP BY currency ORDER BY currency"
        )
        currencies = []
        balanced = True
        for r in rows:
            d = dict(r)
            d["balanced"] = d["debits"] == d["credits"]
            balanced = balanced and d["balanced"]
            currencies.append(d)
        return {"currencies": currencies, "balanced": balanced, "generated_at": iso_now()}

    def account_ledger(self, code: str, limit: int = 100) -> List[dict]:
        acct = self.account(code)
        rows = self.conn.execute(
            "SELECT p.id, p.entry_id, j.ref, j.description, j.created_at, p.direction, p.amount_minor, p.currency "
            "FROM postings p JOIN journal_entries j ON j.id = p.entry_id WHERE p.account_id = ? ORDER BY p.id DESC LIMIT ?",
            (acct["id"], limit),
        )
        return [dict(r) for r in rows]
