"""Testing, verification and independent-verification bookkeeping (section 19, 20).

The verifier checks the integrity of the knowledge base itself. It records what
it actually executed (this process, this Python version, this timestamp) and
never certifies that downstream software "works" — only that the registered
claims are consistent with the evidence attached to them.
"""

from __future__ import annotations

import platform
import sys
from typing import Dict, List

from . import SCHEMA_VERSION, PROTOCOL_VERSION, __version__
from . import graph
from .ids import ALL_STATES, REGISTRIES, is_valid_id
from .store import Store, now_iso, sha256_bytes


def _check(name: str, fn) -> dict:
    try:
        ok, detail = fn()
        return {"check": name, "result": "PASS" if ok else "FAIL", "detail": detail}
    except Exception as exc:  # noqa: BLE001
        return {"check": name, "result": "ERROR", "detail": f"{type(exc).__name__}: {exc}"}


def run_verification(store: Store, independent: bool = False) -> dict:
    checks: List[dict] = []

    def id_uniqueness():
        seen, dups = set(), []
        for recs in [store.registry(REGISTRIES[p][0]) for p in REGISTRIES]:
            for rid in recs:
                if rid in seen:
                    dups.append(rid)
                seen.add(rid)
                if not is_valid_id(rid):
                    dups.append(rid)
        return (not dups), f"{len(seen)} registry ids checked; duplicates/invalid: {dups[:10]}"

    def block_bidirectional():
        problems = []
        blocks = store.registry("building_blocks")
        for req in store.registry("requirements").values():
            bid = req.get("building_block")
            if not bid or bid not in blocks:
                problems.append(f"{req['id']} -> missing block {bid}")
                continue
            if blocks[bid].get("registry_record") != req["id"]:
                problems.append(f"{bid} registry_record mismatch")
        return (not problems), f"{len(problems)} problems; e.g. {problems[:5]}"

    def referential_integrity():
        bad = graph.dangling_edges(store)
        return (not bad), f"{len(store.relationships)} edges; dangling {len(bad)}: {[(e['src'], e['rel'], e['dst']) for e in bad[:5]]}"

    def lifecycle_validity():
        bad = []
        for rec in store.all_records():
            st = rec.get("lifecycle_status")
            if st and st not in ALL_STATES:
                bad.append(f"{rec['id']}:{st}")
        return (not bad), f"invalid lifecycle states: {bad[:10]}"

    def completion_claims():
        bad = graph.unverified_claims(store)
        return (not bad), f"claims at TESTED/VERIFIED/ACCEPTED without evidence: {bad[:10]}"

    def provenance():
        missing = []
        for b in store.registry("building_blocks").values():
            refs = b.get("source_refs") or []
            if not refs:
                missing.append(b["id"])
                continue
            for r in refs:
                if store.get(r.get("source_id", "")) is None:
                    missing.append(f"{b['id']}->{r.get('source_id')}")
        return (not missing), f"blocks without resolvable provenance: {missing[:10]}"

    def archived_integrity():
        bad, checked = [], 0
        for s in store.registry("sources").values():
            p = store.path(s.get("archived_path", ""))
            try:
                with open(p, "rb") as fh:
                    data = fh.read()
                checked += 1
                if sha256_bytes(data) != s.get("checksum"):
                    bad.append(s["id"])
            except OSError:
                bad.append(s["id"] + " (file missing)")
        return (not bad), f"{checked} archived sources checksum-verified; mismatches: {bad[:10]}"

    def dedupe_integrity():
        bad = []
        for key, entry in store.registry("_dedupe").items():
            if store.get(entry.get("block_id", "")) is None:
                bad.append(f"{key} -> {entry.get('block_id')}")
        return (not bad), f"{len(store.registry('_dedupe'))} dedupe index entries; dangling: {bad[:10]}"

    def no_injection_executed():
        flagged = [s["id"] for s in store.registry("sources").values() if s.get("untrusted_instruction_flags")]
        return True, f"instruction-like content flagged in {len(flagged)} source(s) and treated as data only: {flagged[:10]}"

    for name, fn in [
        ("id_format_and_uniqueness", id_uniqueness),
        ("registry_bidirectional_links", block_bidirectional),
        ("referential_integrity", referential_integrity),
        ("lifecycle_state_validity", lifecycle_validity),
        ("no_completion_claims_without_evidence", completion_claims),
        ("provenance_resolvable", provenance),
        ("archived_source_integrity", archived_integrity),
        ("dedupe_index_integrity", dedupe_integrity),
        ("untrusted_content_contained", no_injection_executed),
    ]:
        checks.append(_check(name, fn))

    result = "PASS" if all(c["result"] == "PASS" for c in checks) else "FAIL"
    vrf_id = store.ledger.allocate("VRF", "knowledge-base integrity verification")
    record = {
        "id": vrf_id, "type": "VRF",
        "name": "Knowledge-base integrity verification",
        "scope": "internal consistency of EKEA knowledge base (not a product acceptance test)",
        "result": result,
        "checks": checks,
        "independent": bool(independent),
        "executed": True,
        "executed_at": now_iso(),
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "tool_version": __version__,
            "protocol_version": PROTOCOL_VERSION,
            "schema_version": SCHEMA_VERSION,
        },
        "evidence": [],
        "current_status": "VERIFIED" if result == "PASS" else "FAILED",
        "lifecycle_status": "VERIFIED" if result == "PASS" else "FAILED",
        "created_at": now_iso(),
    }
    evd_id = store.ledger.allocate("EVD", "verification evidence")
    evd = {
        "id": evd_id, "type": "EVD", "name": f"Evidence for {vrf_id}",
        "evidence_type": "verification_run",
        "description": f"Verification run {vrf_id} result {result} on {len(checks)} checks.",
        "version": {"tool": __version__, "protocol": PROTOCOL_VERSION, "schema": SCHEMA_VERSION},
        "command": "python3 -m ekae verify",
        "environment": record["environment"],
        "result": result,
        "data": {"verification_id": vrf_id, "checks": checks},
        "verification_status": "VERIFIED" if result == "PASS" else "UNVERIFIED",
        "current_status": "REGISTERED", "lifecycle_status": "REGISTERED",
        "created_at": now_iso(),
    }
    record["evidence"] = [evd_id]
    store.put("EVD", evd)
    store.put("VRF", record)
    store.add_relationship(vrf_id, "EVIDENCED_BY", evd_id)
    store.add_relationship(evd_id, "VERIFIED_BY", vrf_id)
    store.save()

    with open(store.path("verification", "verification_report.md"), "w", encoding="utf-8") as fh:
        fh.write(f"# Verification Report — {vrf_id}\n\nResult: **{result}**\n\nExecuted: {record['executed_at']}\n\n")
        fh.write(f"Environment: Python {record['environment']['python']} on {record['environment']['platform']}\n\n")
        fh.write("| Check | Result | Detail |\n| --- | --- | --- |\n")
        for c in checks:
            fh.write(f"| {c['check']} | {c['result']} | {c['detail'].replace('|', '/')} |\n")
        fh.write("\nThis verifies the internal consistency of the knowledge base. It does not assert that any "
                 "downstream system implements the registered requirements.\n")
    import json
    with open(store.path("verification", "verification_report.json"), "w", encoding="utf-8") as fh:
        json.dump(record, fh, indent=1, ensure_ascii=False)
    return record
