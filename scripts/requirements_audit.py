#!/usr/bin/env python3
"""WP-AUDIT-01: deterministic, sanitised requirements audit artifact.

Reads the generated knowledge store (registries/requirements.json) and writes
knowledge/financial-system/requirements-audit.json with one record per
registered requirement, plus mutually-exclusive classification counts.

Classifications (derived from the stored evidence_class / proposed flags; no
requirement is invented or removed here):
  - "source_defined":   evidence_class == USER_DEFINED_REQUIREMENT and not proposed
  - "proposed":         proposed is truthy (PROPOSED_IMPLEMENTATION supporting reqs)
  - "documented_fact":  any other evidence_class (e.g. DOCUMENTED_FACT narrative
                        sentences that were extracted into the requirements registry)

Usage:
    python3 scripts/requirements_audit.py --store "$HOME/ks-audit" \
        --out knowledge/financial-system/requirements-audit.json \
        --md knowledge/financial-system/requirements-audit.md
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re

LEGACY_IDS = ["FIN-0001", "FIN-0002", "FIN-0003", "FIN-0004", "FIN-0005"]


def classify(rec: dict) -> str:
    if rec.get("proposed"):
        return "proposed"
    if rec.get("evidence_class") == "USER_DEFINED_REQUIREMENT":
        return "source_defined"
    return "documented_fact"


def _clean(text, limit=240) -> str:
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    return s[:limit]


def build_audit(store_dir: str) -> dict:
    with open(os.path.join(store_dir, "registries", "requirements.json"), encoding="utf-8") as fh:
        reg = json.load(fh)
    recs = list(reg.values()) if isinstance(reg, dict) else list(reg)
    rows = []
    legacy_seen = set()
    for r in sorted(recs, key=lambda x: str(x.get("id", ""))):
        legacy = sorted(r.get("legacy_ids") or [])
        legacy_seen.update(legacy)
        refs = sorted({str(ref.get("symbol")) for ref in (r.get("implementation_refs") or [])
                       if isinstance(ref, dict) and ref.get("symbol")})
        tests = r.get("tests") or []
        sources = sorted({str(s.get("source_id")) for s in (r.get("source_refs") or [])
                          if isinstance(s, dict) and s.get("source_id")})
        rows.append({
            "id": r.get("id"),
            "classification": classify(r),
            "evidence_class": r.get("evidence_class"),
            "proposed": bool(r.get("proposed")),
            "legacy_ids": legacy,
            "lifecycle_status": r.get("lifecycle_status"),
            "current_status": r.get("current_status"),
            "implementation_status": r.get("implementation_status"),
            "acceptance_status": r.get("acceptance_status"),
            "verification_status": r.get("verification_status"),
            "spec_path": r.get("spec_path"),
            "spec_completeness": r.get("spec_completeness"),
            "implementation_symbols": refs,
            "tests": len(tests),
            "sources": sources,
            "acceptance_criteria_count": len(r.get("acceptance_criteria") or []),
            "statement": _clean(r.get("statement") or r.get("description") or r.get("name")),
        })
    counts = collections.Counter(x["classification"] for x in rows)
    lifecycle = collections.Counter((x["classification"], x["lifecycle_status"]) for x in rows)
    gaps = {
        "no_implementation": sum(1 for x in rows if not x["implementation_symbols"]),
        "no_tests": sum(1 for x in rows if not x["tests"]),
        "not_independently_accepted": sum(1 for x in rows if x["acceptance_status"] != "ACCEPTED"),
    }
    return {
        "schema": "financial-system.requirements-audit/v1",
        "generated_from": "ekae knowledge store registries/requirements.json",
        "total_registered": len(rows),
        "classification_counts": {
            "source_defined": counts.get("source_defined", 0),
            "proposed": counts.get("proposed", 0),
            "documented_fact": counts.get("documented_fact", 0),
        },
        "classification_rules": {
            "source_defined": "evidence_class == USER_DEFINED_REQUIREMENT and not proposed",
            "proposed": "proposed is true (PROPOSED_IMPLEMENTATION supporting requirement)",
            "documented_fact": "any other evidence_class",
        },
        "lifecycle_counts": {"%s/%s" % k: v for k, v in sorted(lifecycle.items())},
        "legacy_ids_expected": LEGACY_IDS,
        "legacy_ids_found": sorted(legacy_seen),
        "legacy_ids_all_preserved": set(LEGACY_IDS).issubset(legacy_seen),
        "gaps": gaps,
        "records": rows,
    }


def render_md(audit: dict) -> str:
    c = audit["classification_counts"]
    lines = [
        "# Requirements audit (WP-AUDIT-01)",
        "",
        "Generated deterministically by `scripts/requirements_audit.py` from the",
        "`ekae` knowledge store (`registries/requirements.json`). Classification is",
        "NOT implementation coverage or independent acceptance.",
        "",
        "## Classification (mutually exclusive partition)",
        "",
        "| Classification | Count | Rule |",
        "| --- | --- | --- |",
        "| source_defined | %d | %s |" % (c["source_defined"], audit["classification_rules"]["source_defined"]),
        "| proposed | %d | %s |" % (c["proposed"], audit["classification_rules"]["proposed"]),
        "| documented_fact | %d | %s |" % (c["documented_fact"], audit["classification_rules"]["documented_fact"]),
        "| **total** | **%d** | |" % audit["total_registered"],
        "",
        "## Legacy identifiers",
        "",
        "Expected: %s; preserved: %s (all preserved: %s)." % (
            ", ".join(audit["legacy_ids_expected"]),
            ", ".join(audit["legacy_ids_found"]) or "none",
            audit["legacy_ids_all_preserved"]),
        "",
        "## Gaps (of %d registered records)" % audit["total_registered"],
        "",
        "- without linked implementation symbols: %d" % audit["gaps"]["no_implementation"],
        "- without linked executed tests: %d" % audit["gaps"]["no_tests"],
        "- not independently accepted: %d" % audit["gaps"]["not_independently_accepted"],
        "",
        "## documented_fact records (extraction noise, flagged not removed)",
        "",
    ]
    for r in audit["records"]:
        if r["classification"] == "documented_fact":
            lines.append("- `%s` — %s" % (r["id"], r["statement"]))
    lines += ["", "## proposed records", ""]
    for r in audit["records"]:
        if r["classification"] == "proposed":
            lines.append("- `%s` — %s" % (r["id"], r["statement"]))
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--store", required=True, help="knowledge store directory")
    ap.add_argument("--out", required=True, help="JSON audit output path")
    ap.add_argument("--md", help="Markdown summary output path")
    args = ap.parse_args(argv)
    audit = build_audit(args.store)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(audit, fh, indent=1, ensure_ascii=False, sort_keys=True)
        fh.write("\n")
    if args.md:
        with open(args.md, "w", encoding="utf-8") as fh:
            fh.write(render_md(audit))
    print(json.dumps({"total": audit["total_registered"], "counts": audit["classification_counts"],
                      "legacy_all": audit["legacy_ids_all_preserved"], "gaps": audit["gaps"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
