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
        entry["tags"] = json.loads(entry.pop("tags_json", "[]") or "[]")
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
    def post_entry(self, ref: str, description: str, lines: List[dict], actor: str,
                   pending: bool = False, expires_at: str | None = None,
                   apply_rules: bool = True, _txn: bool = False,
                   chain_id: str | None = None, chain_seq: int | None = None) -> dict:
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
        with _LOCK:
            existing = self.conn.execute("SELECT * FROM journal_entries WHERE ref = ?", (ref,)).fetchone()
            if existing:
                cur = self.get_entry(existing["id"])
                cur_sig = _payload_signature(cur["description"], cur["postings"])
                if cur["description"] != description or cur_sig != signature:
                    raise ApiError(409, "reference_conflict", "reference already used with a different payload")
                return cur

            tags = []
            if apply_rules:
                from .rules import match_tags
                tags = match_tags(self.conn, description, [a["code"] for a, _d, _m in resolved])
            status = "pending" if pending else "posted"
            if not _txn:
                self.conn.execute("BEGIN IMMEDIATE")
            try:
                cur = self.conn.execute(
                    "INSERT INTO journal_entries(ref, description, created_by, created_at, status, expires_at, tags_json, chain_id, chain_seq) "
                    "VALUES (?,?,?,?,?,?,?,?,?)",
                    (ref, description, actor, iso_now(), status, expires_at, json.dumps(tags), chain_id, chain_seq),
                )
                entry_id = int(cur.lastrowid)
                for acct, direction, amount in resolved:
                    self.conn.execute(
                        "INSERT INTO postings(entry_id, account_id, direction, amount_minor, currency) VALUES (?,?,?,?,?)",
                        (entry_id, acct["id"], direction, amount, acct["currency"]),
                    )
                audit(self.conn, actor, "ledger.entry_pending" if pending else "ledger.entry_posted",
                      {"entry_id": entry_id, "ref": ref, "postings": len(resolved), "pending": pending,
                       "expires_at": expires_at, "tags": tags, "chain_id": chain_id})
                if not _txn:
                    self.conn.execute("COMMIT")
            except Exception:
                if not _txn:
                    self.conn.execute("ROLLBACK")
                raise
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
            "COALESCE(SUM(CASE WHEN p.direction='debit' AND j.status IN ('posted','reversed') THEN p.amount_minor ELSE 0 END),0) AS debits, "
            "COALESCE(SUM(CASE WHEN p.direction='credit' AND j.status IN ('posted','reversed') THEN p.amount_minor ELSE 0 END),0) AS credits "
            "FROM accounts a LEFT JOIN postings p ON p.account_id = a.id LEFT JOIN journal_entries j ON j.id = p.entry_id "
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
            "SELECT p.currency, "
            "SUM(CASE WHEN p.direction='debit' THEN p.amount_minor ELSE 0 END) AS debits, "
            "SUM(CASE WHEN p.direction='credit' THEN p.amount_minor ELSE 0 END) AS credits "
            "FROM postings p JOIN journal_entries j ON j.id = p.entry_id "
            "WHERE j.status IN ('posted','reversed') GROUP BY p.currency ORDER BY p.currency"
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
            "SELECT p.id, p.entry_id, j.ref, j.description, j.created_at, j.status AS entry_status, p.direction, p.amount_minor, p.currency "
            "FROM postings p JOIN journal_entries j ON j.id = p.entry_id WHERE p.account_id = ? AND j.status IN ('posted','reversed') ORDER BY p.id DESC LIMIT ?",
            (acct["id"], limit),
        )
        return [dict(r) for r in rows]


    # ---------------------------------------------------------- pending (two-phase)
    def commit_pending(self, entry_id: int, actor: str) -> dict:
        entry = self.get_entry(entry_id)
        if entry["status"] != "pending":
            raise ApiError(409, "not_pending", f"entry is {entry['status']}, not pending")
        if entry.get("expires_at") and entry["expires_at"] < iso_now():
            self.void_pending(entry_id, "expired", actor)
            raise ApiError(409, "pending_expired", "pending entry had expired and was voided")
        self.conn.execute("UPDATE journal_entries SET status='posted' WHERE id=?", (entry_id,))
        audit(self.conn, actor, "ledger.pending_committed", {"entry_id": entry_id, "ref": entry["ref"]})
        return self.get_entry(entry_id)

    def void_pending(self, entry_id: int, reason: str, actor: str) -> dict:
        entry = self.get_entry(entry_id)
        if entry["status"] != "pending":
            raise ApiError(409, "not_pending", f"entry is {entry['status']}, not pending")
        self.conn.execute("UPDATE journal_entries SET status='void' WHERE id=?", (entry_id,))
        audit(self.conn, actor, "ledger.pending_voided", {"entry_id": entry_id, "ref": entry["ref"], "reason": str(reason or "")[:160]})
        return self.get_entry(entry_id)

    def expire_pending(self, actor: str = "system") -> dict:
        now = iso_now()
        rows = list(self.conn.execute("SELECT id, ref, expires_at FROM journal_entries WHERE status='pending' AND expires_at IS NOT NULL AND expires_at < ?", (now,)))
        for r in rows:
            self.conn.execute("UPDATE journal_entries SET status='void' WHERE id=?", (r["id"],))
            audit(self.conn, actor, "ledger.pending_expired", {"entry_id": r["id"], "ref": r["ref"], "expires_at": r["expires_at"]})
        return {"expired": len(rows), "entries": [r["id"] for r in rows]}

    # ---------------------------------------------------------- linked chains
    def post_chain(self, chain_id: str, description: str, legs: List[dict], actor: str) -> dict:
        chain_id = str(chain_id or "").strip()[:60]
        if not chain_id:
            raise ApiError(422, "invalid_chain_id", "chain_id is required")
        if not isinstance(legs, list) or len(legs) < 2 or len(legs) > 20:
            raise ApiError(422, "invalid_chain", "a chain needs 2-20 legs")
        if self.conn.execute("SELECT 1 FROM journal_entries WHERE chain_id = ? LIMIT 1", (chain_id,)).fetchone():
            raise ApiError(409, "chain_exists", f"chain '{chain_id}' already exists")
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            out = []
            for i, leg in enumerate(legs):
                if not isinstance(leg, dict):
                    raise ApiError(422, "invalid_chain", f"leg {i} must be an object")
                entry = self.post_entry(f"{chain_id}-{i + 1}", leg.get("description") or f"{description} [{i + 1}/{len(legs)}]",
                                        leg.get("lines"), actor, _txn=True, chain_id=chain_id, chain_seq=i + 1)
                out.append(entry)
            audit(self.conn, actor, "ledger.chain_posted", {"chain_id": chain_id, "legs": len(out), "total_minor": sum(int(l.get("amount_minor", 0)) for leg in legs for l in (leg.get("lines") or []) if isinstance(l, dict) and l.get("direction") == "debit")})
            self.conn.execute("COMMIT")
            return {"chain_id": chain_id, "entries": out}
        except Exception:
            self.conn.execute("ROLLBACK")
            raise

    def chain(self, chain_id: str) -> dict:
        rows = list(self.conn.execute("SELECT id FROM journal_entries WHERE chain_id = ? ORDER BY chain_seq", (chain_id,)))
        if not rows:
            raise ApiError(404, "chain_not_found", f"chain '{chain_id}' does not exist")
        return {"chain_id": chain_id, "entries": [self.get_entry(r["id"]) for r in rows]}

    # ---------------------------------------------------------- query + text format
    def query_entries(self, account: str | None = None, direction: str | None = None, min_amount: int | None = None,
                      description_contains: str | None = None, tag: str | None = None, status: str | None = None,
                      limit: int = 200) -> List[dict]:
        sql = ("SELECT DISTINCT j.id FROM journal_entries j LEFT JOIN postings p ON p.entry_id = j.id "
               "LEFT JOIN accounts a ON a.id = p.account_id WHERE 1=1")
        args = []
        if account:
            sql += " AND a.code = ?"; args.append(account)
        if direction:
            sql += " AND p.direction = ?"; args.append(direction)
        if min_amount is not None:
            sql += " AND p.amount_minor >= ?"; args.append(int(min_amount))
        if description_contains:
            sql += " AND j.description LIKE ?"; args.append("%" + description_contains + "%")
        if status:
            sql += " AND j.status = ?"; args.append(status)
        if tag:
            sql += " AND j.tags_json LIKE ?"; args.append('%"' + tag + '"%')
        sql += " ORDER BY j.id DESC LIMIT ?"; args.append(max(1, min(int(limit), 500)))
        return [self.get_entry(r["id"]) for r in self.conn.execute(sql, args)]

    def export_text(self) -> str:
        out = ["# Financial System Build plain-text ledger export (v1)"]
        for e in reversed(self.list_entries(1000)):
            out.append(f'entry "{e["ref"]}" "{e["description"]}" status={e["status"]}')
            for p in e["postings"]:
                out.append(f'  {p["direction"]} {p["account_code"]} {p["amount_minor"]}')
        return "\n".join(out) + "\n"

    def import_text(self, text: str, actor: str) -> dict:
        import re as _re
        entries, cur = [], None
        for raw in (text or "").splitlines():
            line = raw.rstrip()
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            m = _re.match(r'^entry\s+"([^"]+)"\s+"([^"]*)"(?:\s+status=(\w+))?\s*$', line.strip())
            if m:
                cur = {"ref": m.group(1), "description": m.group(2), "status": m.group(3) or "posted", "lines": []}
                entries.append(cur)
                continue
            m = _re.match(r'^\s+(debit|credit)\s+(\S+)\s+(\d+)\s*$', line)
            if m and cur is not None:
                cur["lines"].append({"direction": m.group(1), "account_code": m.group(2), "amount_minor": int(m.group(3))})
                continue
            raise ApiError(422, "invalid_text", f"unrecognised line: {line[:60]}")
        imported = skipped = 0
        for e in entries:
            if self.conn.execute("SELECT 1 FROM journal_entries WHERE ref = ?", (e["ref"],)).fetchone():
                skipped += 1
                continue
            self.post_entry(e["ref"], e["description"] or "imported entry", e["lines"], actor,
                            pending=(e["status"] == "pending"))
            imported += 1
        return {"parsed": len(entries), "imported": imported, "skipped_existing": skipped}
