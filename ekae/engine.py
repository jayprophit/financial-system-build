"""The engineering execution loop (protocol section 25), implemented as an
orchestrated, restartable pipeline:

DISCOVER -> INGEST -> VALIDATE -> PARSE -> EXTRACT -> CLASSIFY -> REGISTER
-> DEDUPLICATE -> RECONCILE -> MAP -> TRACE -> GAP ANALYSIS -> SPECIFY
-> PLAN (work packages) -> VERIFY -> REPORT -> EXPORT -> CHECKPOINT
"""

from __future__ import annotations

import json
import os
import re
from typing import Dict, List, Optional

from . import export, graph, report, spec, trace, verify
from .architecture import LAYER_NAMES
from .blocks import BlockBuilder, propose_supporting_requirements
from .ingest import ingest_path
from .reconcile import reconcile_file
from .store import Store, now_iso


def run(store: Store, paths: Optional[List[str]] = None, project: str = "",
        external_registries: Optional[List[str]] = None, max_specs: int = 2000,
        max_work_packages: int = 0, do_export: bool = True, do_verify: bool = True,
        checkpoint_label: str = "pipeline run") -> dict:
    summary: dict = {"started_at": now_iso(), "paths": paths or [], "steps": {}}
    if project:
        store.manifest["project"] = project

    # ------------------------------------------------------------- 1. ingest
    new_sources: List[dict] = []
    for p in paths or []:
        for rec in ingest_path(store, p, project=project):
            new_sources.append(rec)
    summary["steps"]["ingest"] = {"sources_seen": len(new_sources),
                                  "sources_new": len([s for s in new_sources if not s.get("_already_ingested")]),
                                  "sources_unchanged": len([s for s in new_sources if s.get("_already_ingested")])}

    # ------------------------------------------- 2. extract + register blocks
    builder = BlockBuilder(store, project=project or "default")
    all_items: List[dict] = []
    source_block_counts: Dict[str, int] = {}
    # only process sources that have no blocks yet (incremental, section 26)
    have_blocks = set()
    for b in store.registry("building_blocks").values():
        for r in b.get("source_refs", []):
            have_blocks.add(r["source_id"])

    seen_sources = set()
    for src in new_sources:
        if src["id"] in seen_sources or src["id"] in have_blocks:
            continue
        seen_sources.add(src["id"])
        from .extract import extract_source
        items = extract_source(store, src)
        all_items.extend(items)
        count = _register_items(store, builder, items, src)
        source_block_counts[src["id"]] = count

    with open(store.path("extracted", "items.jsonl"), "a", encoding="utf-8") as fh:
        for it in all_items:
            fh.write(json.dumps(it, ensure_ascii=False) + "\n")
    summary["steps"]["extract_register"] = {
        "items_extracted": len(all_items),
        "blocks_created": len(builder.created),
        "duplicates_resolved": builder.duplicates_resolved,
        "proposed_requirements_created": builder.proposed_created,
        "blocks_per_source": source_block_counts,
    }

    # ------------------------------------------------- 3. reconcile registries
    recon = []
    for reg_path in external_registries or []:
        srcs = ingest_path(store, reg_path, project=project)
        if not srcs:
            continue
        src = srcs[0]
        if src["id"] in have_blocks:
            # already reconciled previously — re-run only if new source
            continue
        try:
            recon.append(reconcile_file(store, os.path.abspath(reg_path), src, project=project))
        except Exception as exc:  # noqa: BLE001
            recon.append({"error": f"{type(exc).__name__}: {exc}", "source_id": src["id"]})
    summary["steps"]["reconcile"] = recon

    # ------------------------------------------------------- 4. architecture map
    layers_map: Dict[str, List[str]] = {name: [] for name in LAYER_NAMES}
    for blk_id, blk in store.registry("building_blocks").items():
        for layer in blk.get("architecture_layers", []):
            layers_map.setdefault(layer, []).append(blk_id)
    with open(store.path("mappings", "architecture.json"), "w", encoding="utf-8") as fh:
        json.dump({"generated_at": now_iso(),
                   "layers": {k: {"blocks": sorted(v), "count": len(v)} for k, v in layers_map.items()}},
                  fh, indent=1)
    summary["steps"]["architecture_map"] = {"layers_with_blocks": len([k for k, v in layers_map.items() if v])}

    # ------------------------------------------- 5. trace + gaps + graph
    matrix = trace.build_matrix(store)
    trace.write_matrix(store, matrix)
    finds = trace.findings(store, matrix)
    gap_ids = trace.register_gaps(store, finds)
    analysis = graph.analyse(store)
    summary["steps"]["trace_gap_graph"] = {
        "requirements_traced": len(matrix), "gaps": len(gap_ids),
        "graph": {"nodes": analysis["nodes"], "edges": analysis["edges"],
                  "dangling_edges": len(analysis["dangling_edges"]), "cycles": len(analysis["cycles"])},
    }

    # --------------------------------------- 6. specifications + work packages
    reqs = store.registry("requirements")
    source_defined = sorted(
        [r for r in reqs.values() if r.get("source_refs") and not r.get("proposed")
         and r.get("evidence_class") != "PROPOSED_IMPLEMENTATION"],
        key=lambda r: (0 if r.get("priority") == "HIGH" else 1, r["id"]))
    specs_made = []
    for r in source_defined[:max_specs]:
        sp = spec.generate_spec(store, r["id"])
        specs_made.append(sp["spec_id"])
    wp_made = []
    if max_work_packages:
        for r in source_defined[:max_work_packages]:
            wp = spec.generate_work_package(store, r["id"], target_repo=project)
            wp_made.append(wp["id"])
    summary["steps"]["specify_plan"] = {"specs_generated": specs_made, "work_packages": wp_made}

    store.save()
    analysis = graph.analyse(store)

    # --------------------------------------------- 7. reports, verify, export
    metrics = report.write_reports(store, analysis, finds)
    summary["steps"]["report"] = {"coverage": {k: v for k, v in metrics.items() if not k.startswith("_")}}
    if do_verify:
        vrf = verify.run_verification(store)
        summary["steps"]["verify"] = {"verification_id": vrf["id"], "result": vrf["result"]}
    if do_export:
        outs = export.export_all(store)
        summary["steps"]["export"] = {"files": [os.path.relpath(o, store.root) for o in outs]}
    cp = store.checkpoint(checkpoint_label, extra={"blocks_created": len(builder.created)})
    summary["steps"]["checkpoint"] = cp["checkpoint_id"]
    summary["finished_at"] = now_iso()
    with open(store.path("reports", f"run-{cp['checkpoint_id']}.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=1, ensure_ascii=False)
    return summary


def _register_items(store: Store, builder: BlockBuilder, items: List[dict], src: dict) -> int:
    count = 0
    parent_index: Dict[str, dict] = {}
    for item in items:
        blk_id = builder.register_item(item, src)
        if not blk_id:
            continue
        count += 1
        rec_id = item.get("_rec_id")
        # compound sentence hierarchy: atomics after the head depend on the head
        cp = item.get("compound_parent")
        if cp:
            key = re.sub(r"\W+", " ", cp.lower()).strip()
            head = parent_index.get(key)
            if head and item.get("extra", {}).get("atomic_index", 0) > 0:
                store.add_relationship(rec_id, "DERIVED_FROM", head["rec_id"],
                                       evidence="atomic clause of compound requirement sentence")
                store.add_relationship(head["rec_id"], "CONTAINS", rec_id)
                head_blk = store.get(head["blk_id"])
                if head_blk is not None and rec_id not in head_blk["dependencies"]:
                    head_blk["dependencies"].append(rec_id)
            elif head is None:
                parent_index[key] = {"rec_id": rec_id, "blk_id": blk_id}

        # proposed supporting requirements (only for source-defined requirements)
        if (item.get("kind") == "requirement" and item.get("_evidence_class") == "USER_DEFINED_REQUIREMENT"
                and not item.get("extra", {}).get("derived")):
            for prop in propose_supporting_requirements("USER_DEFINED_REQUIREMENT", item.get("text", "")):
                builder.register_proposed(blk_id, rec_id, prop["name"], prop["category"])
    return count
