"""Build the Financial System knowledge base from the finance sources and code.

Full mode (default):
    python3 scripts/build_financial_knowledge.py --out knowledge-store
Showcase mode (curated excerpt committed under knowledge/financial-system):
    python3 scripts/build_financial_knowledge.py --showcase knowledge/financial-system
"""

import argparse
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ekae.engine import run  # noqa: E402
from ekae.store import Store  # noqa: E402

SOURCES = os.path.join(ROOT, "sources")
LEGACY = os.path.join(ROOT, "registries", "legacy-financial-requirements.json")
CODE = os.path.join(ROOT, "financial_system")


def _make_public_locations_portable(value):
    """Keep checkout-local source provenance without exporting machine paths."""
    if isinstance(value, list):
        return [_make_public_locations_portable(item) for item in value]
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            if key == "original_location" and isinstance(item, str) and os.path.isabs(item):
                # This curated excerpt is public. The full knowledge store still
                # retains its ingestion provenance for local verification.
                relative = os.path.relpath(item, ROOT)
                if relative == os.pardir or relative.startswith(os.pardir + os.sep):
                    result[key] = "[external location withheld]"
                else:
                    result[key] = relative.replace(os.sep, "/")
            else:
                result[key] = _make_public_locations_portable(item)
        return result
    return value


def compile_knowledge(out_dir: str, keep_showcase: bool = False, showcase_dir: str = "") -> dict:
    store = Store(out_dir)
    summary = run(store, paths=[SOURCES, CODE], external_registries=[LEGACY],
                  project="financial-system-build", max_work_packages=3,
                  checkpoint_label="financial system knowledge build")
    if keep_showcase:
        if os.path.exists(showcase_dir):
            shutil.rmtree(showcase_dir)
        keep = [
            "manifest.json",
            "reports/coverage.md", "reports/coverage.json",
            "traceability/matrix.md",
            "verification/verification_report.md",
            "mappings/architecture.json",
        ]
        for rel in keep:
            src = store.path(rel)
            if os.path.exists(src):
                dst = os.path.join(showcase_dir, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                if rel.endswith(".json"):
                    with open(src, encoding="utf-8") as fh:
                        portable = _make_public_locations_portable(json.load(fh))
                    with open(dst, "w", encoding="utf-8") as fh:
                        json.dump(portable, fh, indent=1, ensure_ascii=False)
                else:
                    shutil.copyfile(src, dst)
        for sub, limit in (("specifications", 8), ("work-packages", 3)):
            files = sorted(os.listdir(store.path(sub)))[:limit]
            os.makedirs(os.path.join(showcase_dir, sub), exist_ok=True)
            for f in files:
                shutil.copyfile(store.path(sub, f), os.path.join(showcase_dir, sub, f))
        showcase = {
            "generated_from": ["sources/", "registries/legacy-financial-requirements.json", "financial_system/"],
            "registry_counts": store.counts(),
            "block_ids": sorted(store.registry("building_blocks")),
            "requirement_ids": sorted(store.registry("requirements")),
            "legacy_ids_preserved": sorted({x for r in store.registry("requirements").values() for x in r.get("legacy_ids", [])}),
            "implementation_links": [
                {"requirement": r["id"], "legacy_ids": r.get("legacy_ids", []),
                 "implementation_refs": [ref.get("symbol") for ref in r.get("implementation_refs", [])]}
                for r in store.registry("requirements").values() if r.get("implementation_refs")
            ],
            "sources": {s["id"]: {"name": s["name"], "status": s["processing_status"]} for s in store.registry("sources").values()},
            "verification": summary["steps"].get("verify"),
            "coverage": summary["steps"]["report"]["coverage"],
        }
        with open(os.path.join(showcase_dir, "showcase.json"), "w", encoding="utf-8") as fh:
            json.dump(showcase, fh, indent=1, ensure_ascii=False)
        summary["showcase"] = showcase_dir
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="knowledge-store", help="full knowledge store directory")
    ap.add_argument("--showcase", default="", help="also write a curated excerpt to this directory")
    args = ap.parse_args()
    summary = compile_knowledge(args.out, bool(args.showcase), args.showcase)
    st = summary["steps"]
    print(json.dumps({
        "ingest": st["ingest"],
        "extract": {k: v for k, v in st["extract_register"].items() if k != "blocks_per_source"},
        "reconcile": st.get("reconcile"),
        "trace": st["trace_gap_graph"],
        "specs": len(st["specify_plan"]["specs_generated"]),
        "work_packages": len(st["specify_plan"]["work_packages"]),
        "verify": st.get("verify"),
        "showcase": args.showcase or None,
    }, indent=1))


if __name__ == "__main__":
    main()
