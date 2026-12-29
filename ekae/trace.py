"""Requirements traceability, gap analysis and gap registration (protocol sections 11 and 14)."""

from __future__ import annotations

import json
from collections import defaultdict
from typing import Dict, List

from .store import Store, now_iso
from . import graph


def _rels_by(store: Store):
    out_from = defaultdict(list)
    out_to = defaultdict(list)
    for e in store.relationships:
        out_from[e["src"]].append(e)
        out_to[e["dst"]].append(e)
    return out_from, out_to


def build_matrix(store: Store) -> List[dict]:
    out_from, out_to = _rels_by(store)
    rows: List[dict] = []
    for req_id, rec in sorted(store.registry("requirements").items()):
        blk_id = rec.get("building_block")
        blk = store.get(blk_id) if blk_id else None
        source_ids = sorted({r["source_id"] for r in rec.get("source_refs", [])})
        tests = sorted({e["dst"] for e in out_from.get(req_id, []) if e["rel"] == "TESTED_BY"} |
                       {e["dst"] for e in out_from.get(blk_id or "", []) if e["rel"] == "TESTED_BY"})
        impl = []
        for e in out_from.get(req_id, []):
            if e["rel"] in ("IMPLEMENTS", "SATISFIES"):
                impl.append(e["dst"])
        for e in out_from.get(blk_id or "", []):
            if e["rel"] in ("IMPLEMENTS", "SATISFIES") and e["dst"] not in impl:
                impl.append(e["dst"])
        for e in out_to.get(req_id, []):
            if e["rel"] in ("IMPLEMENTS", "SATISFIES") and e["src"] not in impl and store.get(e["src"]) is not None:
                src_rec = store.get(e["src"]) or {}
                impl.append(src_rec.get("qualname") or e["src"])
        rows.append({
            "requirement_id": req_id,
            "legacy_ids": rec.get("legacy_ids", []),
            "name": rec.get("name", ""),
            "statement": rec.get("statement", rec.get("description", "")),
            "evidence_class": rec.get("evidence_class", ""),
            "sources": source_ids,
            "building_block": blk_id or "",
            "architecture_layers": rec.get("architecture_layers", []),
            "implementation": impl + [r.get("symbol") or r.get("source_id") for r in rec.get("implementation_refs", [])],
            "tests": tests,
            "evidence": rec.get("evidence", []),
            "lifecycle_status": rec.get("lifecycle_status", ""),
            "verification_status": rec.get("verification_status", "UNVERIFIED"),
            "acceptance_status": rec.get("acceptance_status", "PENDING"),
            "proposed": bool(rec.get("proposed")),
            "legacy_status": rec.get("legacy_status", ""),
        })
    return rows


def findings(store: Store, matrix: List[dict]) -> Dict[str, List[str]]:
    out_from, out_to = _rels_by(store)
    sources = store.registry("sources")
    blocks = store.registry("building_blocks")
    extracted_sources = set()
    for b in blocks.values():
        for r in b.get("source_refs", []):
            extracted_sources.add(r["source_id"])

    f: Dict[str, List[str]] = {
        "requirements_without_implementation": [],
        "implementations_without_requirements": [],
        "components_without_tests": [],
        "tests_without_acceptance_criteria": [],
        "dependencies_without_providers": [],
        "interfaces_without_consumers": [],
        "features_without_evidence": [],
        "documents_without_extracted_records": [],
        "building_blocks_without_architecture_mappings": [],
        "completed_claims_without_verification": [],
        "requirements_without_source": [],
    }
    covered_sources = set()
    for row in matrix:
        covered_sources.update(row["sources"])
        if not row["implementation"] and row["lifecycle_status"] not in ("PROPOSED",):
            f["requirements_without_implementation"].append(row["requirement_id"])
        if not row["sources"]:
            f["requirements_without_source"].append(row["requirement_id"])
        if row["lifecycle_status"] in ("IMPLEMENTED", "INTEGRATED", "TESTED", "VERIFIED",
                                       "INDEPENDENTLY VERIFIED", "ACCEPTED") and not row["evidence"]:
            f["completed_claims_without_verification"].append(row["requirement_id"])

    for blk_id, blk in blocks.items():
        if not blk.get("architecture_layers"):
            f["building_blocks_without_architecture_mappings"].append(blk_id)
        if blk.get("type") == "Implementation" and not blk.get("implementation_location"):
            f["implementations_without_requirements"].append(blk_id)

    for src_id in sources:
        if src_id not in covered_sources and sources[src_id].get("extracted_characters", 0) > 0:
            # a source that yielded zero building blocks
            if not any(e["src"] == src_id for e in store.relationships):
                f["documents_without_extracted_records"].append(src_id)

    for tst_id, tst in store.registry("tests").items():
        acc = tst.get("acceptance_criteria") or []
        linked_req = [e["src"] for e in out_to.get(tst_id, []) if e["rel"] == "TESTED_BY"]
        if not acc and not linked_req:
            f["tests_without_acceptance_criteria"].append(tst_id)

    for cmp_id, cmp in store.registry("components").items():
        if cmp.get("lifecycle_status") in ("IMPLEMENTED", "INTEGRATED", "TESTED", "VERIFIED"):
            if not any(e["rel"] == "TESTED_BY" for e in out_from.get(cmp_id, [])):
                f["components_without_tests"].append(cmp_id)

    for dif_id, dif in store.registry("interfaces").items():
        if not dif.get("consumers") and not any(e["rel"] == "CONSUMES" for e in out_to.get(dif_id, [])):
            f["interfaces_without_consumers"].append(dif_id)

    for dep_id, dep in store.registry("dependencies").items():
        if not dep.get("provider"):
            f["dependencies_without_providers"].append(dep_id)

    for feat_id, feat in store.registry("features").items():
        if not feat.get("evidence"):
            f["features_without_evidence"].append(feat_id)

    f["components_without_tests"] += [x for x in graph.components_without_tests(store) if x not in f["components_without_tests"]]
    f["completed_claims_without_verification"] += [x for x in graph.unverified_claims(store) if x not in f["completed_claims_without_verification"]]
    return f


GAP_ACTIONS = {
    "requirements_without_implementation": ("Create bounded work packages to implement or explicitly defer each requirement.", "HIGH"),
    "implementations_without_requirements": ("Attach the implementation to an approved requirement or design decision, or mark it as technical debt.", "MEDIUM"),
    "components_without_tests": ("Add unit/integration tests linked with TESTED_BY and record executed evidence.", "HIGH"),
    "tests_without_acceptance_criteria": ("Approve acceptance criteria before claiming test acceptance.", "MEDIUM"),
    "dependencies_without_providers": ("Register a provider or remove the dependency.", "MEDIUM"),
    "interfaces_without_consumers": ("Identify consumers or deprecate the interface.", "LOW"),
    "features_without_evidence": ("Provide evidence (test, benchmark, verification record) or downgrade lifecycle status.", "MEDIUM"),
    "documents_without_extracted_records": ("Re-run extraction or record why the source has no engineering value.", "MEDIUM"),
    "building_blocks_without_architecture_mappings": ("Map the block to at least one architecture layer.", "LOW"),
    "completed_claims_without_verification": ("Reopen the claim: lifecycle status exceeds available evidence.", "HIGH"),
    "requirements_without_source": ("Restore provenance or mark the requirement as orphaned.", "HIGH"),
}


def register_gaps(store: Store, f: Dict[str, List[str]]) -> List[str]:
    existing = {}
    for gid, g in store.registry("gaps").items():
        existing[g.get("gap_key")] = gid
    ids = []
    for key, items in f.items():
        if not items:
            continue
        if key in existing:
            g = store.get(existing[key])
            g["affected"] = items
            g["count"] = len(items)
            g["updated_at"] = now_iso()
            ids.append(g["id"])
            continue
        action, severity = GAP_ACTIONS.get(key, ("Investigate.", "MEDIUM"))
        gid = store.ledger.allocate("GAP", f"gap analysis: {key}")
        store.put("GAP", {
            "id": gid, "type": "GAP", "gap_key": key, "name": key.replace("_", " ").title(),
            "description": f"{len(items)} item(s) fall into the gap category '{key}'.",
            "gap_type": key, "affected": items, "count": len(items),
            "recommended_action": action, "severity": severity,
            "current_status": "REGISTERED", "lifecycle_status": "REGISTERED",
            "verification_status": "UNVERIFIED", "created_at": now_iso(), "updated_at": now_iso(),
        })
        for item in items[:200]:
            if store.get(item) is not None:
                store.add_relationship(gid, "ADDRESSES_GAP", item, verification_status="UNVERIFIED")
        ids.append(gid)
    return ids


def write_matrix(store: Store, matrix: List[dict]) -> None:
    path_json = store.path("traceability", "matrix.json")
    with open(path_json, "w", encoding="utf-8") as fh:
        json.dump(matrix, fh, indent=1, ensure_ascii=False)
    lines = ["# Requirements Traceability Matrix", "",
             "| Requirement | Name | Source | Block | Layers | Implementation | Tests | Lifecycle | Verification |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in matrix:
        lines.append("| {req} | {name} | {src} | {blk} | {lay} | {imp} | {tst} | {lc} | {ver} |".format(
            req=r["requirement_id"] + (f" ({', '.join(r['legacy_ids'])})" if r["legacy_ids"] else ""),
            name=r["name"].replace("|", "/")[:60],
            src=", ".join(r["sources"]) or "—",
            blk=r["building_block"] or "—",
            lay=", ".join(r["architecture_layers"][:2]) or "—",
            imp=", ".join(str(x) for x in r["implementation"]) or "—",
            tst=", ".join(r["tests"]) or "—",
            lc=r["lifecycle_status"] or "—",
            ver=r["verification_status"] or "—",
        ))
    with open(store.path("traceability", "matrix.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
