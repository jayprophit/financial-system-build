"""Progress and coverage reporting (protocol section 24).

Every metric reports numerator, denominator, scope and measurement method.
If a denominator is zero/unknown the percent is None ("unknown"), never
invented. Unrelated metrics are never combined into an overall percentage.
"""

from __future__ import annotations

import json
import os
from typing import Dict, List, Optional

from .architecture import LAYER_NAMES
from .store import Store, now_iso

VALID_EXECUTED = {"PASS", "FAIL", "ERROR"}


def _metric(n: int, d: int, scope: str, method: str, unit: str = "items") -> dict:
    return {
        "numerator": n, "denominator": d, "unit": unit,
        "percent": round(100.0 * n / d, 1) if d else None,
        "scope": scope, "method": method,
    }


def metrics(store: Store) -> Dict[str, dict]:
    sources = store.registry("sources")
    blocks = store.registry("building_blocks")
    reqs = store.registry("requirements")
    specs = store.registry("_specs")
    tests = store.registry("tests")
    verification = store.registry("verification")

    total_src = len(sources)
    parsed = [s for s in sources.values() if s.get("processing_status") in ("INGESTED", "PARTIAL") and s.get("extracted_characters", 0) > 0]
    text_sources = [s for s in sources.values() if s.get("source_type") != "binary"]

    sources_with_blocks = set()
    for b in blocks.values():
        for r in b.get("source_refs", []):
            sources_with_blocks.add(r["source_id"])

    req_ids = list(reqs.keys())
    approved_reqs = [r for r in reqs.values() if r.get("evidence_class") == "USER_DEFINED_REQUIREMENT" and not r.get("proposed")]

    def linked(req, rels=("IMPLEMENTS", "SATISFIES")):
        out = bool(req.get("implementation_refs"))
        if out:
            return True
        for e in store.relationships:
            if e["rel"] in rels and (e["src"] == req["id"] or e["src"] == req.get("building_block") or e["dst"] == req["id"]):
                return True
        return False

    def tested(req):
        if req.get("tests"):
            return True
        executed = False
        for e in store.relationships:
            if e["rel"] == "TESTED_BY" and e["src"] in (req["id"], req.get("building_block")):
                t = store.get(e["dst"])
                if t and t.get("result") in VALID_EXECUTED and t.get("executed"):
                    executed = True
        return executed

    def verified(req):
        for e in store.relationships:
            if e["rel"] == "VERIFIED_BY" and e["src"] in (req["id"], req.get("building_block")):
                v = store.get(e["dst"])
                if v and v.get("result") == "PASS" and v.get("independent"):
                    return True
        return False

    def integrated(req):
        return req.get("lifecycle_status") in ("INTEGRATED", "TESTED", "VERIFIED", "INDEPENDENTLY VERIFIED", "ACCEPTED", "MAINTAINED")

    def accepted(req):
        return req.get("acceptance_status") == "ACCEPTED"

    blocks_with_layers = [b for b in blocks.values() if b.get("architecture_layers")]
    layers_used = set()
    for b in blocks.values():
        layers_used.update(b.get("architecture_layers", []))
    typed_prefixes = ["REQ", "CAP", "FTR", "MEC", "FNC", "CMP", "MOD", "SVC", "INT", "API", "PRT", "ALG", "DAT", "SCH", "CFG", "SEC", "UIX", "TST", "DPL", "RSK", "ADR", "GAP", "KNW"]
    type_counts = {}
    from .ids import REGISTRIES
    for p in typed_prefixes:
        type_counts[p] = len(store.registry(REGISTRIES[p][0]))

    m = {
        "source_ingestion_coverage": _metric(
            len(parsed), len(text_sources),
            "all non-binary sources discovered in this build",
            "sources with an archived copy and successfully parsed text / non-binary sources discovered"),
        "extraction_coverage": _metric(
            len([s for s in sources_with_blocks if s in sources]), len([s for s in text_sources if s.get("extracted_characters", 0) > 0]),
            "parsed text sources",
            "parsed sources that produced at least one registered building block / parsed sources"),
        "registration_coverage": _metric(
            len(blocks), len(blocks),
            "extracted candidate items registered as canonical building blocks",
            "canonical BLK records / canonical BLK records (candidates skipped as duplicates are reported separately)"),
        "architecture_mapping_coverage": _metric(
            len(blocks_with_layers), len(blocks),
            "all building blocks",
            "blocks mapped to at least one of the 40 protocol architecture layers / all blocks"),
        "architecture_layer_breadth": _metric(
            len(layers_used & set(LAYER_NAMES)), len(LAYER_NAMES),
            "40 protocol architecture layers",
            "layers referenced by at least one block / 40 layers"),
        "specification_coverage": _metric(
            len([r for r in approved_reqs if r["id"] in specs]), len(approved_reqs),
            "source-defined (non-proposed) requirements",
            "requirements with a generated specification / source-defined requirements"),
        "implementation_coverage": _metric(
            len([r for r in approved_reqs if linked(r)]), len(approved_reqs),
            "source-defined requirements",
            "requirements with a linked implementation reference or IMPLEMENTS/SATISFIES edge / source-defined requirements"),
        "integration_coverage": _metric(
            len([r for r in approved_reqs if integrated(r)]), len(approved_reqs),
            "source-defined requirements",
            "requirements whose lifecycle is INTEGRATED or later / source-defined requirements"),
        "testing_coverage": _metric(
            len([r for r in approved_reqs if tested(r)]), len(approved_reqs),
            "source-defined requirements",
            "requirements linked to an executed test result / source-defined requirements"),
        "independent_verification_coverage": _metric(
            len([r for r in approved_reqs if verified(r)]), len(approved_reqs),
            "source-defined requirements",
            "requirements linked via VERIFIED_BY to a PASSING independent verification record / source-defined requirements"),
        "acceptance_coverage": _metric(
            len([r for r in approved_reqs if accepted(r)]), len(approved_reqs),
            "source-defined requirements",
            "requirements with acceptance_status ACCEPTED / source-defined requirements"),
    }
    m["_counts"] = {
        "sources_discovered": total_src,
        "sources_accessible": len(text_sources),
        "sources_processed": len(parsed),
        "sources_partial": len([s for s in sources.values() if s.get("processing_status") == "PARTIAL"]),
        "sources_inaccessible": len([s for s in sources.values() if s.get("processing_status") == "INACCESSIBLE"]),
        "sources_without_blocks": sorted([sid for sid in text_sources if sid["id"] not in sources_with_blocks], key=lambda s: s["id"]),
        "building_blocks": len(blocks),
        "requirements": len(req_ids),
        "source_defined_requirements": len(approved_reqs),
        "proposed_requirements": len([r for r in reqs.values() if r.get("proposed")]),
        "tests_registered": len(tests),
        "tests_executed": len([t for t in tests.values() if t.get("executed")]),
        "verification_records": len(verification),
        "registry_type_counts": type_counts,
        "layers_used": sorted(layers_used, key=LAYER_NAMES.index),
        "gaps": len(store.registry("gaps")),
    }
    return m


def write_reports(store: Store, analysis: dict | None = None, findings: dict | None = None) -> dict:
    m = metrics(store)
    with open(store.path("reports", "coverage.json"), "w", encoding="utf-8") as fh:
        json.dump({"generated_at": now_iso(), "metrics": m}, fh, indent=1, ensure_ascii=False)

    lines = ["# Coverage and Progress Report", "",
             f"Generated: {now_iso()}", "",
             "Percentages are shown only where a denominator exists; `unknown` means the denominator is zero or not measurable.", "",
             "| Metric | Progress | Percent | Scope | Method |", "| --- | --- | --- | --- | --- |"]
    for k, v in m.items():
        if k.startswith("_"):
            continue
        pct = "unknown" if v["percent"] is None else f"{v['percent']}%"
        lines.append(f"| {k} | {v['numerator']}/{v['denominator']} | {pct} | {v['scope']} | {v['method']} |")
    c = m["_counts"]
    lines += ["", "## Inventory counts", ""]
    for k in ("sources_discovered", "sources_accessible", "sources_processed", "sources_partial",
              "sources_inaccessible", "building_blocks", "requirements", "source_defined_requirements",
              "proposed_requirements", "tests_registered", "tests_executed", "verification_records", "gaps"):
        lines.append(f"- **{k}**: {c[k]}")
    lines += ["", "## Registry counts", ""]
    for k, v in c["registry_type_counts"].items():
        if v:
            lines.append(f"- {k}: {v}")
    lines += ["", "## Architecture layers used", "", ", ".join(c["layers_used"]) or "none"]
    if findings:
        lines += ["", "## Traceability findings", ""]
        for k, v in findings.items():
            lines.append(f"- **{k}**: {len(v)}" + (f" — {', '.join(v[:8])}{' …' if len(v) > 8 else ''}" if v else ""))
    if analysis:
        lines += ["", "## Graph analysis", "",
                  f"- nodes: {analysis['nodes']}",
                  f"- edges: {analysis['edges']}",
                  f"- dangling edges: {len(analysis['dangling_edges'])}",
                  f"- cycles (DEPENDS_ON/REQUIRES/PROPOSED_FROM): {len(analysis['cycles'])}",
                  f"- orphan blocks: {len(analysis['orphan_blocks'])}",
                  f"- unverified completion claims: {len(analysis['unverified_claims'])}"]
    with open(store.path("reports", "coverage.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return m
