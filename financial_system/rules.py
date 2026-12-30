"""Ledger transaction rules (firefly-iii style): deterministic tagging of journal entries."""
from __future__ import annotations
from .store_audit import ApiError, audit, iso_now

FIELDS = ("description", "account", "currency")
OPS = ("contains", "equals", "starts_with")


def _match(rule: dict, description: str, accounts: list) -> bool:
    val = str(rule["value"]).lower()
    if rule["field"] == "description":
        hay = [description.lower()]
    else:
        hay = [a.lower() for a in accounts]
    for h in hay:
        if rule["op"] == "contains" and val in h:
            return True
        if rule["op"] == "equals" and h == val:
            return True
        if rule["op"] == "starts_with" and h.startswith(val):
            return True
    return False


def list_rules(conn) -> list:
    out = []
    for r in conn.execute("SELECT * FROM ledger_rules ORDER BY id"):
        d = dict(r); d["enabled"] = bool(d["enabled"]); out.append(d)
    return out


def _get(conn, rid: int) -> dict:
    row = conn.execute("SELECT * FROM ledger_rules WHERE id = ?", (rid,)).fetchone()
    if not row:
        raise ApiError(404, "rule_not_found", f"rule {rid} does not exist")
    d = dict(row); d["enabled"] = bool(d["enabled"]); return d


def create_rule(conn, session: dict, name: str, field: str, op: str, value: str, tag: str) -> dict:
    if not session or session.get("role") not in ("trader", "admin"):
        raise ApiError(403, "forbidden", "traders or administrators may manage ledger rules")
    if field not in FIELDS:
        raise ApiError(422, "invalid_field", "field must be description, account or currency")
    if op not in OPS:
        raise ApiError(422, "invalid_op", "op must be contains, equals or starts_with")
    name = str(name or "").strip()[:80]; value = str(value or "").strip(); tag = str(tag or "").strip()[:40]
    if len(name) < 2 or not value or not tag:
        raise ApiError(422, "invalid_rule", "name, value and tag are required")
    cur = conn.execute("INSERT INTO ledger_rules(name, field, op, value, tag, enabled, created_by, created_at) VALUES (?,?,?,?,?,1,?,?)",
                       (name, field, op, value, tag, session["email"], iso_now()))
    rid = int(cur.lastrowid)
    audit(conn, session["email"], "ledger_rule.created", {"rule_id": rid, "field": field, "op": op, "tag": tag})
    return _get(conn, rid)


def delete_rule(conn, session: dict, rid: int) -> dict:
    if not session or session.get("role") not in ("trader", "admin"):
        raise ApiError(403, "forbidden", "traders or administrators may manage ledger rules")
    _get(conn, rid)
    conn.execute("DELETE FROM ledger_rules WHERE id = ?", (rid,))
    audit(conn, session["email"], "ledger_rule.deleted", {"rule_id": rid})
    return {"deleted": True, "rule_id": rid}


def match_tags(conn, description: str, accounts: list) -> list:
    tags = []
    try:
        rules = [dict(r) for r in conn.execute("SELECT * FROM ledger_rules WHERE enabled = 1 ORDER BY id")]
    except Exception:
        return tags
    for r in rules:
        if _match(r, description, accounts) and r["tag"] not in tags:
            tags.append(r["tag"])
    return sorted(tags)


def apply_rules_to_existing(conn, session: dict) -> dict:
    if not session or session.get("role") not in ("trader", "admin"):
        raise ApiError(403, "forbidden", "traders or administrators may apply rules")
    import json
    updated = 0
    for e in conn.execute("SELECT id, description, tags_json FROM journal_entries"):
        accounts = [r["code"] for r in conn.execute("SELECT a.code FROM accounts a JOIN postings p ON p.account_id=a.id WHERE p.entry_id=?", (e["id"],))]
        new_tags = match_tags(conn, e["description"], accounts)
        if new_tags != json.loads(e["tags_json"] or "[]"):
            conn.execute("UPDATE journal_entries SET tags_json=? WHERE id=?", (json.dumps(new_tags), e["id"]))
            updated += 1
    audit(conn, session["email"], "ledger_rule.applied", {"updated": updated})
    return {"updated": updated}
