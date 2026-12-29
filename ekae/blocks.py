"""Atomic building block creation and registration (protocol sections 6, 7, 13).

Each candidate item becomes a canonical building block (BLK) plus its typed
registry record (REQ/CAP/CMP/...). Duplicates are merged into the canonical
record while preserving every source reference. Supporting requirements are
proposed with an explicit PROPOSED evidence class.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from .architecture import (CATEGORIES, HIERARCHY_LEVELS, TYPE_TO_LEVEL, classify_category,
                           infer_block_type, map_layers)
from .classify import classify_item
from .store import Store, now_iso

BLOCK_TYPE_TO_PREFIX = {
    "Requirement": "REQ", "Capability": "CAP", "Feature": "FTR", "Mechanism": "MEC",
    "Function": "FNC", "Component": "CMP", "Module": "MOD", "Subsystem": "SYS",
    "Service": "SVC", "Interface": "INT", "API": "API", "Protocol": "PRT",
    "Algorithm": "ALG", "DataModel": "DAT", "Schema": "SCH", "Configuration": "CFG",
    "SecurityControl": "SEC", "UserInterface": "UIX", "Test": "TST",
    "Deployment": "DPL", "Implementation": "CMP", "Risk": "RSK",
    "DesignDecision": "ADR", "Gap": "GAP", "Constraint": "BLK", "Assumption": "BLK",
    "Concept": "KNW", "Architecture": "ARC", "ResearchHypothesis": "BLK",
}
KIND_TO_BLOCK_TYPE = {
    "requirement": "Requirement", "capability": "Capability", "concept": "Concept",
    "knowledge": "Concept", "risk": "Risk", "constraint": "Constraint",
    "assumption": "Assumption", "decision": "DesignDecision", "question": "Gap",
    "test": "Test", "data": "DataModel", "data_row": "DataModel",
    "function": "Function", "component": "Component", "code_block": "Implementation",
    "configuration": "Configuration", "integration": "Component",
}

PRIORITY_BY_EVIDENCE = {
    "USER_DEFINED_REQUIREMENT": "HIGH",
    "EXISTING_IMPLEMENTATION": "MEDIUM",
    "DESIGN_DECISION": "MEDIUM",
    "PROPOSED_IMPLEMENTATION": "LOW",
}
SECURITY_WORDS = re.compile(r"\b(encrypt|authentication|authoris|authoriz|permission|credential|access control|privacy|secure|secret|token|key management)\b", re.I)


def title_from_text(text: str, limit: int = 80) -> str:
    t = re.sub(r"^[-*•\d.)\s]+", "", text).strip()
    t = re.sub(r"\s+", " ", t)
    # drop a leading subject before a normative modal for a concise name
    m = re.search(r"\b(must(?:\s+not)?|shall(?:\s+not)?|should(?:\s+not)?|is required to|are required to|needs? to)\b", t, re.I)
    if m and m.start() < 90:
        subj = t[: m.start()].strip()
        pred = t[m.end():].strip()
        modal = re.sub(r"\s+", " ", m.group(1).lower())
        if subj and pred:
            if "not" in modal.split() and len(pred.split()) > 2:
                t = f"{'Must' if modal.startswith('must') else 'Shall' if modal.startswith('shall') else 'Should' if modal.startswith('should') else modal.capitalize()} not {pred}"
            elif len(pred.split()) <= 2 and subj and not re.match(r"^(the|a|an|it|system|application|service)\b", subj.lower()):
                t = f"{subj} {pred}"
            else:
                t = pred
    t = t[:limit].rstrip(" ,;:-")
    return (t[:1].upper() + t[1:]) if t else "Untitled"


# --------------------------------------------------------------------------
# Proposed supporting requirements (clearly marked PROPOSED, never approved)
# --------------------------------------------------------------------------
SUPPORT_RULES: List[Tuple[str, str, List[Tuple[str, str]]]] = [
    (r"sync(?:hroni[sz])?|cross-device|replicat", "Synchronisation", [
        ("Synchronisation recovery after interrupted transfer", "Reliability"),
        ("Synchronisation status interface", "User experience"),
        ("Cross-device identity management", "Identity"),
    ]),
    (r"encrypt|end-to-end", "Security", [
        ("Encryption key management and rotation", "Security"),
    ]),
    (r"cloud|remote storage|object storage", "Cloud", [
        ("User-controlled storage provider configuration", "Configuration"),
        ("Backup and restore of remote data", "Reliability"),
    ]),
    (r"offline", "Offline", [
        ("Offline change queue and replay", "Storage"),
        ("Reconnect reconciliation after offline edits", "Synchronisation"),
    ]),
    (r"authenticat|log ?in|sign ?in", "Identity", [
        ("Session management and expiry", "Identity"),
    ]),
    (r"\bapi\b|endpoint|interface contract", "API", [
        ("API versioning and contract tests", "Testing"),
    ]),
    (r"storage|database|persist", "Storage", [
        ("Backup and recovery", "Reliability"),
    ]),
    (r"user interface|\bui\b|display|dashboard|screen", "UI", [
        ("Accessibility conformance for the interface", "User experience"),
    ]),
    (r"conflict resolution", "Data", [
        ("Deterministic conflict resolution policy", "Data management"),
    ]),
]


def propose_supporting_requirements(evidence_class: str, text: str) -> List[dict]:
    """Proposed supporting requirements derived by rule. Only for requirements
    and only as PROPOSED_IMPLEMENTATION evidence."""
    if evidence_class not in ("USER_DEFINED_REQUIREMENT", "DOCUMENTED_FACT"):
        return []
    low = text.lower()
    out, seen = [], set()
    for pattern, domain, props in SUPPORT_RULES:
        if re.search(pattern, low):
            for name, cat in props:
                key = name.lower()
                if key in seen or key in low:
                    continue
                seen.add(key)
                out.append({"name": name, "category": cat})
    return out


class BlockBuilder:
    def __init__(self, store: Store, project: str = "default", owner: str = "unassigned"):
        self.store = store
        self.project = project
        self.owner = owner
        self.dedupe = store.registry("_dedupe")
        self._token_index: Dict[str, List[str]] = {}
        for blk_id, entry in self.dedupe.items():
            self._token_index[blk_id] = entry.get("tokens", [])
        self.created: List[str] = []
        self.duplicates_resolved = 0
        self.proposed_created = 0

    # ------------------------------------------------------------- dedupe
    @staticmethod
    def _tokens(normalized: str) -> List[str]:
        stop = {"the", "a", "an", "of", "to", "and", "or", "for", "in", "on", "with", "is", "are", "be", "by", "that", "this", "must", "shall", "should", "system", "it"}
        return sorted({w for w in normalized.split() if w not in stop and len(w) > 2})

    def _find_duplicate(self, normalized: str, block_type: str) -> Optional[str]:
        exact = self.dedupe.get(normalized)
        if exact:
            return exact["block_id"]
        toks = set(self._tokens(normalized))
        if len(toks) < 3:
            return None
        best, best_j = None, 0.0
        for key, entry in self.dedupe.items():
            if entry.get("block_type") != block_type:
                continue
            other = set(entry.get("tokens", []))
            if not other:
                continue
            j = len(toks & other) / len(toks | other)
            if j > best_j and entry.get("block_id"):
                best, best_j = entry["block_id"], j
        if best and best_j >= 0.88:
            return best
        return None

    # ------------------------------------------------------------ register
    def _block_record(self, blk_id: str, name: str, description: str, block_type: str,
                      category: str, layers: List[str], evidence_class: str, confidence: str,
                      source_refs: List[dict], priority: str, flags: List[str], extra: dict) -> dict:
        level = TYPE_TO_LEVEL.get(block_type, "Capability")
        return {
            "id": blk_id,
            "name": name,
            "description": description,
            "category": category,
            "subcategory": (layers[0] if layers else "General"),
            "type": block_type,
            "hierarchy_level": level,
            "hierarchy_rank": HIERARCHY_LEVELS.index(level) if level in HIERARCHY_LEVELS else -1,
            "purpose": description,
            "source_refs": source_refs,
            "evidence_class": evidence_class,
            "evidence_confidence": confidence,
            "functional_requirements": ([description] if block_type in ("Requirement", "Feature", "Capability") else []),
            "non_functional_requirements": [f"Security: {description}"] if SECURITY_WORDS.search(description) else [],
            "inputs": "UNKNOWN" if not extra.get("signature") else extra.get("signature"),
            "outputs": "UNKNOWN",
            "processing_logic": "UNKNOWN — no implementation evidence yet",
            "dependencies": [],
            "interfaces": [],
            "consumers": [],
            "providers": [],
            "preconditions": [],
            "postconditions": [],
            "configuration": [],
            "security_requirements": [description] if SECURITY_WORDS.search(description) else [],
            "failure_conditions": [],
            "error_handling": "",
            "platform_compatibility": "UNKNOWN",
            "hardware_compatibility": "UNKNOWN",
            "implementation_location": extra.get("implementation_location", ""),
            "acceptance_criteria": extra.get("acceptance_criteria", []),
            "test_requirements": extra.get("test_requirements", []),
            "current_status": "MAPPED",
            "lifecycle_status": "MAPPED",
            "verification_status": "UNVERIFIED",
            "acceptance_status": "PENDING",
            "priority": priority,
            "risk_level": "MEDIUM" if SECURITY_WORDS.search(description) else "LOW",
            "owner": self.owner,
            "architecture_layers": layers,
            "project": self.project,
            "flags": sorted(set(flags)),
            "legacy_ids": extra.get("legacy_ids", []),
            "duplicate_refs": [],
            "registry_record": extra.get("registry_record", ""),
            "version": "1.0.0",
            "version_history": [{"version": "1.0.0", "at": now_iso(), "change": "created from source extraction"}],
            "created_at": now_iso(),
            "updated_at": now_iso(),
        }

    def register_item(self, item: dict, source: dict) -> Optional[str]:
        kind = item.get("kind", "")
        block_type = item.get("block_type") or KIND_TO_BLOCK_TYPE.get(kind) or infer_block_type(item.get("text", ""))
        text = item.get("text", "").strip()
        if not text:
            return None
        evidence_class, confidence, basis = classify_item(item, source)
        normalized = item.get("normalized") or re.sub(r"\W+", " ", text.lower()).strip()

        dup = self._find_duplicate(normalized, block_type)
        if dup:
            canon = self.store.get(dup)
            ref = self.source_ref(item, source)
            if canon is not None:
                if ref not in canon["source_refs"]:
                    canon["source_refs"].append(ref)
                if source["id"] not in canon["duplicate_refs"]:
                    canon["duplicate_refs"].append(source["id"])
            self.store.add_relationship(source["id"], "DUPLICATES", dup, evidence=f"duplicate extracted item from {source['id']} merged into {dup}")
            self.duplicates_resolved += 1
            return None

        blk_id = self.store.ledger.allocate("BLK", f"block for {source['id']}")
        name = item.get("extra", {}).get("legacy_name") or title_from_text(text)
        description = text
        layers = map_layers(description + " " + " ".join(item.get("section", "").split()), item.get("layers"))
        category = classify_category(description)
        priority = PRIORITY_BY_EVIDENCE.get(evidence_class, "LOW")
        if (item.get("extra", {}).get("modal") or "").startswith(("must", "shall")):
            priority = "HIGH"
        flags = list(item.get("flags", []))
        if item.get("compound_parent"):
            flags.append("DERIVED_FROM_COMPOUND_SENTENCE")
        acceptance = []
        extra = dict(item.get("extra", {}))
        if extra.get("legacy_acceptance"):
            acceptance.append({"text": extra["legacy_acceptance"], "status": "IMPORTED_FROM_EXISTING_REGISTRY"})
        if block_type == "Requirement" and not acceptance:
            acceptance.append({"text": f"The delivered system demonstrably satisfies: {text}", "status": "PROPOSED_UNREVIEWED"})
        extra["acceptance_criteria"] = acceptance
        extra["legacy_ids"] = [extra["legacy_id"]] if extra.get("legacy_id") else []
        if source.get("source_type") == "code":
            extra["implementation_location"] = f"{source.get('origin')}:{item.get('line_start')}"

        ref = self.source_ref(item, source)
        blk = self._block_record(blk_id, name, description, block_type, category, layers,
                                 evidence_class, confidence, [ref], priority, flags, extra)
        blk["confidence_basis"] = basis
        blk["extraction"] = {"kind": kind, "section": item.get("section", ""), "line_start": item.get("line_start"),
                             "line_end": item.get("line_end"), "compound_parent": item.get("compound_parent", "")}

        # typed registry record
        prefix = BLOCK_TYPE_TO_PREFIX.get(block_type, "BLK")
        rec_id = self.store.ledger.allocate(prefix, f"record for {blk_id}")
        blk["registry_record"] = rec_id
        rec = self._typed_record(rec_id, prefix, blk, item, source, evidence_class, confidence, basis)
        self.store.put(prefix, rec)
        blk["legacy_ids"] = list(set(blk["legacy_ids"]) | set(rec.get("legacy_ids", [])))
        self.store.put("BLK", blk)

        # dedupe index
        self.dedupe[normalized] = {"block_id": blk_id, "block_type": block_type,
                                   "tokens": self._tokens(normalized)}
        self.dedupe[blk_id] = {"block_id": blk_id, "block_type": block_type,
                               "tokens": self._tokens(normalized)}
        self.store._dirty.add("_dedupe")

        # relationships
        self.store.add_relationship(blk_id, "DERIVED_FROM", source["id"], evidence=ref.get("locator", ""))
        self.store.add_relationship(rec_id, "DOCUMENTED_BY", source["id"], evidence=ref.get("locator", ""))
        self.store.add_relationship(rec_id, "DESCRIBED_BY", blk_id)
        self.store.add_relationship(blk_id, "PART_OF", source["id"], evidence="extracted from section " + str(item.get("section", "")))
        # architecture layer entities
        for layer in layers:
            arc = self._ensure_layer_entity(layer)
            self.store.add_relationship(blk_id, "PART_OF", arc)

        self.created.append(blk_id)
        item["_blk_id"] = blk_id
        item["_rec_id"] = rec_id
        item["_evidence_class"] = evidence_class
        item["_layers"] = layers

        # code/implementation refs: an existing implementation block can satisfy a requirement only by explicit evidence, not by heuristics
        if prefix in ("FNC", "CMP") and source.get("source_type") == "code":
            rec["implementation_refs"] = [{"source_id": source["id"], "symbol": extra.get("qualname", ""),
                                           "line_start": item.get("line_start"), "line_end": item.get("line_end")}]
            rec["lifecycle_status"] = "IMPLEMENTED"
            rec["verification_status"] = "UNVERIFIED"
        return blk_id

    def source_ref(self, item: dict, source: dict) -> dict:
        loc = f"{source.get('origin') or source.get('name')}"
        sec = item.get("section") or ""
        ls, le = item.get("line_start"), item.get("line_end")
        line_part = f"lines {ls}-{le}" if le and le != ls else (f"line {ls}" if ls else "")
        return {
            "source_id": source["id"],
            "section": sec,
            "line_start": ls, "line_end": le,
            "revision": source.get("version", "1"),
            "checksum": source.get("content_checksum", ""),
            "locator": ", ".join(x for x in [loc, sec, line_part] if x),
            "compound_parent": item.get("compound_parent"),
        }

    def _typed_record(self, rec_id: str, prefix: str, blk: dict, item: dict, source: dict,
                      evidence_class: str, confidence: str, basis: str) -> dict:
        rec = {
            "id": rec_id,
            "type": prefix,
            "name": blk["name"],
            "description": blk["description"],
            "building_block": blk["id"],
            "source_refs": blk["source_refs"],
            "evidence_class": evidence_class,
            "confidence": confidence,
            "confidence_basis": basis,
            "architecture_layers": blk["architecture_layers"],
            "category": blk["category"],
            "priority": blk["priority"],
            "current_status": "MAPPED" if evidence_class != "PROPOSED_IMPLEMENTATION" else "PROPOSED",
            "lifecycle_status": "MAPPED" if evidence_class != "PROPOSED_IMPLEMENTATION" else "PROPOSED",
            "verification_status": "UNVERIFIED",
            "acceptance_status": "PENDING",
            "implementation_status": "NOT_IMPLEMENTED",
            "implementation_refs": [],
            "tests": [],
            "evidence": [],
            "dependencies": [],
            "interfaces": [],
            "legacy_ids": [],
            "version": "1.0.0",
            "created_at": now_iso(),
        }
        extra = item.get("extra", {})
        if prefix == "REQ":
            rec.update({
                "requirement_type": "functional",
                "statement": blk["description"],
                "acceptance_criteria": blk["acceptance_criteria"],
                "derived_from_compound_sentence": bool(item.get("compound_parent")),
                "compound_parent_text": item.get("compound_parent") or "",
                "derived_atomic_index": extra.get("atomic_index", 0),
                "proposed": evidence_class == "PROPOSED_IMPLEMENTATION",
            })
            if extra.get("legacy_id"):
                rec["legacy_ids"] = [extra["legacy_id"]]
                rec["legacy_status"] = extra.get("legacy_status", "")
                rec["legacy_evidence_class"] = extra.get("legacy_evidence_class", "")
                rec["legacy_dependencies"] = extra.get("legacy_dependencies", [])
                rec["parent_system"] = extra.get("parent_system", "")
                rec["engine"] = extra.get("engine", "")
            if rec["proposed"]:
                rec["current_status"] = "PROPOSED"
                rec["lifecycle_status"] = "PROPOSED"
        elif prefix == "FNC":
            rec.update({"signature": extra.get("signature", ""), "qualname": extra.get("qualname", ""),
                        "docstring": extra.get("docstring", "")})
        elif prefix == "CMP":
            rec.update({"docstring": extra.get("docstring", ""), "qualname": extra.get("qualname", "")})
        elif prefix == "TST":
            rec.update({"test_requirements": [blk["description"]],
                        "test_ref": extra.get("test_ref", ""), "suite": extra.get("suite", ""),
                        "executed": bool(extra.get("executed", False)),
                        "result": extra.get("planned_result", "NOT_RUN") if extra.get("executed") else "NOT_RUN",
                        "acceptance_criteria": [],
                        "evidence": [],
                        "note": "registered from a test plan; execution evidence has not been recorded"})
        elif prefix == "KNW":
            rec.update({"knowledge_type": item.get("kind", "concept")})
        elif prefix == "GAP":
            rec.update({"description": blk["description"], "gap_type": "open_question"})
        return rec

    def _ensure_layer_entity(self, layer: str) -> str:
        arc_reg = self.store.registry("architecture")
        for rec in arc_reg.values():
            if rec.get("layer") == layer:
                return rec["id"]
        arc_id = self.store.ledger.allocate("ARC", f"layer {layer}")
        self.store.put("ARC", {
            "id": arc_id, "type": "ARC", "name": f"Architecture layer: {layer}", "layer": layer,
            "kind": "architecture_layer", "description": f"Protocol section 9 layer '{layer}'",
            "current_status": "REGISTERED", "lifecycle_status": "REGISTERED",
            "verification_status": "UNVERIFIED", "created_at": now_iso(),
        })
        return arc_id

    # ------------------------------------------------- proposed requirements
    def register_proposed(self, base_blk_id: str, base_rec_id: str, name: str, category: str) -> Optional[str]:
        base = self.store.get(base_blk_id)
        base_rec = self.store.get(base_rec_id)
        if not base or not base_rec:
            return None
        normalized = re.sub(r"\W+", " ", name.lower()).strip()
        if self._find_duplicate(normalized, "Requirement"):
            return None
        blk_id = self.store.ledger.allocate("BLK", "proposed supporting requirement")
        rec_id = self.store.ledger.allocate("REQ", "proposed supporting requirement")
        layers = map_layers(name + " " + base.get("description", ""))
        blk = self._block_record(
            blk_id, name,
            f"Proposed supporting requirement for {base_rec_id}: {name}. Not approved; requires validation.",
            "Requirement", category, layers, "PROPOSED_IMPLEMENTATION", "LOW",
            base["source_refs"], "LOW", ["PROPOSED_SUPPORTING", "NOT_APPROVED"], {"registry_record": rec_id},
        )
        blk["confidence_basis"] = "rule-based supporting-requirement proposal; no source statement"
        blk["acceptance_criteria"] = [{"text": f"Proposed acceptance criterion for '{name}' — requires owner approval.", "status": "PROPOSED_UNREVIEWED"}]
        blk["current_status"] = "PROPOSED"
        blk["lifecycle_status"] = "PROPOSED"
        self.store.put("BLK", blk)
        rec = {
            "id": rec_id, "type": "REQ", "name": name, "description": blk["description"],
            "building_block": blk_id, "source_refs": base["source_refs"],
            "evidence_class": "PROPOSED_IMPLEMENTATION", "confidence": "LOW",
            "confidence_basis": "rule-based proposal, not stated in any source",
            "architecture_layers": layers, "category": category, "priority": "LOW",
            "current_status": "PROPOSED", "lifecycle_status": "PROPOSED",
            "verification_status": "UNVERIFIED", "acceptance_status": "PENDING",
            "implementation_status": "NOT_IMPLEMENTED", "implementation_refs": [], "tests": [],
            "evidence": [], "dependencies": [], "interfaces": [], "legacy_ids": [],
            "requirement_type": "proposed_supporting", "statement": blk["description"],
            "acceptance_criteria": blk["acceptance_criteria"], "proposed": True,
            "proposed_from": base_rec_id, "version": "1.0.0", "created_at": now_iso(),
        }
        self.store.put("REQ", rec)
        self.dedupe[normalized] = {"block_id": blk_id, "block_type": "Requirement", "tokens": self._tokens(normalized)}
        self.dedupe[blk_id] = {"block_id": blk_id, "block_type": "Requirement", "tokens": self._tokens(normalized)}
        self.store._dirty.add("_dedupe")
        self.store.add_relationship(rec_id, "PROPOSED_FROM", base_rec_id, evidence="rule-based proposal")
        self.store.add_relationship(blk_id, "PROPOSED_FROM", base_blk_id, evidence="rule-based proposal")
        self.store.add_relationship(blk_id, "DERIVED_FROM", base["source_refs"][0]["source_id"], evidence="proposed from source statement")
        for layer in layers:
            self.store.add_relationship(blk_id, "PART_OF", self._ensure_layer_entity(layer))
        self.proposed_created += 1
        return rec_id
