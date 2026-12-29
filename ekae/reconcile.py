"""Existing software and registry reconciliation (protocol sections 12 and 13).

Imports existing requirement registries (for example the Genesis INF / GEN-REQ
programme) WITHOUT overwriting authoritative records, WITHOUT renumbering
permanent IDs, and WITHOUT treating registry entries as implementation
evidence.
"""

from __future__ import annotations

import json
import re
from typing import Dict, List, Optional

from .architecture import classify_category, map_layers
from .blocks import BlockBuilder, title_from_text
from .ids import ALL_STATES
from .store import Store, now_iso


def _extract_records(obj) -> List[dict]:
    if isinstance(obj, dict) and isinstance(obj.get("requirements"), list):
        return obj["requirements"]
    if isinstance(obj, dict) and isinstance(obj.get("records"), list):
        return obj["records"]
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict) and (obj.get("req_id") or obj.get("id")):
        return [obj]
    return []


def reconcile_file(store: Store, path: str, source: dict, project: str = "") -> dict:
    with open(path, encoding="utf-8") as fh:
        try:
            obj = json.load(fh)
        except json.JSONDecodeError:
            obj = [json.loads(l) for l in fh if l.strip()]
    records = _extract_records(obj)
    builder = BlockBuilder(store, project=project or source.get("repository") or "default")
    stats = {"total": 0, "imported_new": 0, "merged_duplicates": 0, "preserved_legacy_ids": [], "errors": []}
    legacy_to_new: Dict[str, str] = {}

    for i, r in enumerate(records):
        if not isinstance(r, dict):
            stats["errors"].append(f"record {i} is not an object")
            continue
        stats["total"] += 1
        legacy_id = str(r.get("req_id") or r.get("id") or "")
        text = str(r.get("description") or r.get("statement") or r.get("requirement") or r.get("name") or "").strip()
        if not text:
            stats["errors"].append(f"record {i} has no description text (legacy id '{legacy_id}')")
            continue
        normalized = re.sub(r"\W+", " ", text.lower()).strip()
        dup = builder._find_duplicate(normalized, "Requirement")
        if dup:
            blk = store.get(dup)
            rec = store.get(blk["registry_record"]) if blk and blk.get("registry_record") else None
            if blk is not None:
                if legacy_id and legacy_id not in blk["legacy_ids"]:
                    blk["legacy_ids"].append(legacy_id)
                blk["source_refs"].append({
                    "source_id": source["id"], "section": f"record {legacy_id or i}",
                    "line_start": None, "line_end": None, "revision": "1",
                    "checksum": source.get("content_checksum", ""),
                    "locator": f"{source.get('origin')} :: {legacy_id or ('record ' + str(i))}",
                })
                blk.setdefault("version_history", []).append(
                    {"version": blk.get("version", "1.0.0"), "at": now_iso(),
                     "change": f"reconciled legacy id {legacy_id} from {source['id']}"})
            if rec is not None and legacy_id:
                rec.setdefault("legacy_ids", [])
                if legacy_id not in rec["legacy_ids"]:
                    rec["legacy_ids"].append(legacy_id)
            if legacy_id:
                legacy_to_new[legacy_id] = dup
            stats["merged_duplicates"] += 1
            store.add_relationship(source["id"], "DUPLICATES", dup, evidence=f"legacy id {legacy_id}")
            continue

        # new record
        item = {
            "kind": "requirement", "text": text, "normalized": normalized,
            "section": str(r.get("source_section_title") or r.get("section_title") or "imported registry"),
            "line_start": None, "line_end": None, "confidence": "HIGH",
            "confidence_basis": "imported from existing structured registry",
            "evidence_class": "USER_DEFINED_REQUIREMENT",
            "block_type": "Requirement",
            "extra": {
                "legacy_id": legacy_id, "legacy_name": r.get("name", ""),
                "legacy_status": r.get("ladder_state") or r.get("status") or "",
                "legacy_evidence_class": r.get("evidence_class", ""),
                "legacy_dependencies": r.get("dependencies", []) or [],
                "legacy_acceptance": r.get("acceptance", ""),
                "parent_system": r.get("parent", ""), "engine": r.get("engine", ""),
                "original_text": text, "modal": "imported",
            },
        }
        blk_id = builder.register_item(item, source)
        if not blk_id:
            stats["merged_duplicates"] += 1
            continue
        blk = store.get(blk_id)
        rec = store.get(item["_rec_id"])
        legacy_state = (item["extra"]["legacy_status"] or "").upper()
        # never promote lifecycle beyond what the legacy record claims
        if legacy_state in ALL_STATES:
            rec["legacy_lifecycle_status"] = legacy_state
            rec["current_status"] = "MAPPED"
        rec["reconciled_from"] = {"source_id": source["id"], "legacy_id": legacy_id,
                                  "legacy_status": item["extra"]["legacy_status"],
                                  "legacy_evidence_class": item["extra"]["legacy_evidence_class"]}
        if r.get("implementation_refs"):
            rec["requested_implementation_refs"] = list(r.get("implementation_refs") or [])
        blk["reconciliation"] = rec["reconciled_from"]
        if legacy_id:
            blk["legacy_ids"] = sorted(set(blk["legacy_ids"]) | {legacy_id})
            legacy_to_new[legacy_id] = rec["id"]
            stats["preserved_legacy_ids"].append(legacy_id)
        stats["imported_new"] += 1

    # second pass: link legacy dependency ids to newly-mapped record ids
    for legacy_id, rec_id in legacy_to_new.items():
        rec = store.get(rec_id)
        blk_id = rec.get("building_block") if rec else None
        blk = store.get(blk_id) if blk_id else None
        deps = (rec or {}).get("legacy_dependencies", [])
        for dep in deps:
            target = legacy_to_new.get(dep)
            if target:
                store.add_relationship(rec_id, "DEPENDS_ON", target, evidence=f"legacy dependency {dep}")
                if blk is not None and target not in blk["dependencies"]:
                    blk["dependencies"].append(target)
            else:
                stats.setdefault("unresolved_legacy_dependencies", []).append({"from": legacy_id, "dep": dep})

    # third pass: link requested implementation references to existing code
    # blocks (EXISTING_IMPLEMENTATION evidence only; never sets TESTED/VERIFIED)
    linked_refs = []
    code_index = {}
    for blk in store.registry("building_blocks").values():
        if blk.get("evidence_class") != "EXISTING_IMPLEMENTATION":
            continue
        typed = store.get(blk.get("registry_record", "")) or {}
        for key in (typed.get("qualname"), typed.get("symbol"), blk.get("name")):
            if key:
                code_index[str(key)] = blk
    for legacy_id, rec_id in legacy_to_new.items():
        rec = store.get(rec_id)
        if not rec:
            continue
        for ref in rec.pop("requested_implementation_refs", []) or []:
            symbol = str(ref).split("::")[-1]
            target = code_index.get(symbol)
            if target is None:
                stats.setdefault("unresolved_implementation_refs", []).append({"from": legacy_id, "ref": ref})
                continue
            rec.setdefault("implementation_refs", []).append(
                {"building_block": target["id"], "registry_record": target.get("registry_record"),
                 "symbol": symbol, "source_id": (target.get("source_refs") or [{}])[0].get("source_id")})
            rec["implementation_status"] = "PARTIAL_IMPLEMENTATION_LINKED"
            if rec.get("lifecycle_status") in ("MAPPED", "REGISTERED", "SPECIFIED", "EXTRACTED"):
                rec["lifecycle_status"] = "IMPLEMENTED"
            store.add_relationship(target.get("registry_record") or target["id"], "IMPLEMENTS", rec_id,
                                   evidence=f"legacy implementation reference {ref}")
            linked_refs.append({"requirement": rec_id, "symbol": symbol, "block": target["id"]})
    stats["implementation_refs_linked"] = linked_refs
    stats["duplicates_resolved_by_builder"] = builder.duplicates_resolved
    stats["source_id"] = source["id"]
    return stats
