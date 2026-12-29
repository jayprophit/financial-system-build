"""Run the full pipeline into a temporary store and copy a small, curated
excerpt into examples/engineering-knowledge (used for documentation and CI
checks). The full store is intentionally not committed."""

import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from ekae.engine import run  # noqa: E402
from ekae.store import Store  # noqa: E402

OUT = os.path.join(HERE, "engineering-knowledge")
SOURCES = os.path.join(HERE, "sources")
REGISTRY = os.path.join(HERE, "external-registry", "legacy-inf-registry.json")


def main():
    tmp = tempfile.mkdtemp(prefix="ekea-showcase-")
    try:
        store = Store(os.path.join(tmp, "kb"))
        summary = run(store, paths=[SOURCES], external_registries=[REGISTRY], project="demo",
                      max_work_packages=2, checkpoint_label="committed example build")
        if os.path.exists(OUT):
            shutil.rmtree(OUT)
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
                dst = os.path.join(OUT, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(src, dst)
        for sub in ("specifications", "work-packages"):
            files = sorted(os.listdir(store.path(sub)))[:6 if sub == "specifications" else 2]
            os.makedirs(os.path.join(OUT, sub), exist_ok=True)
            for f in files:
                shutil.copyfile(store.path(sub, f), os.path.join(OUT, sub, f))
        showcase = {
            "generated_from": "examples/sources + examples/external-registry/legacy-inf-registry.json",
            "registry_counts": store.counts(),
            "block_ids": sorted(store.registry("building_blocks")),
            "requirement_ids": sorted(store.registry("requirements")),
            "legacy_ids_preserved": sorted({x for r in store.registry("requirements").values() for x in r.get("legacy_ids", [])}),
            "sources": {s["id"]: {"name": s["name"], "status": s["processing_status"]} for s in store.registry("sources").values()},
            "verification": summary["steps"].get("verify"),
            "coverage": summary["steps"]["report"]["coverage"],
        }
        with open(os.path.join(OUT, "showcase.json"), "w", encoding="utf-8") as fh:
            json.dump(showcase, fh, indent=1, ensure_ascii=False)
        print("showcase written:", OUT, "blocks:", len(showcase["block_ids"]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
