"""Command-line interface: python3 -m ekae <command>."""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import List

from . import __version__, export, graph, report, spec as spec_mod, trace, verify
from .engine import run as run_pipeline
from .ingest import ingest_path, discover
from .reconcile import reconcile_file
from .store import Store, now_iso

DEFAULT_ROOT = "engineering-knowledge"


def _store(args) -> Store:
    return Store(args.root)


def cmd_init(args) -> int:
    if os.path.exists(os.path.join(args.root, "manifest.json")):
        print(f"Store already exists at {os.path.abspath(args.root)} (preserved, nothing overwritten).")
    else:
        os.makedirs(args.root, exist_ok=True)
        Store(args.root)
        print(f"Initialised engineering knowledge store at {os.path.abspath(args.root)}")
    s = _store(args)
    if args.project:
        s.manifest["project"] = args.project
        s.save()
    return 0


def cmd_ingest(args) -> int:
    s = _store(args)
    for p in args.paths:
        recs = ingest_path(s, p, project=args.project or s.manifest.get("project", ""))
        for r in recs:
            print(f"{r['id']}  {r['processing_status']:<12} {r['name']}  ({r['size_bytes']} bytes)")
    return 0


def cmd_run(args) -> int:
    s = _store(args)
    summary = run_pipeline(
        s, paths=args.paths, project=args.project or s.manifest.get("project", ""),
        external_registries=args.registry or [], max_specs=args.max_specs,
        max_work_packages=args.work_packages, do_export=not args.no_export,
        do_verify=not args.no_verify, checkpoint_label=args.label or "cli run",
    )
    if args.json:
        print(json.dumps(summary, indent=1, ensure_ascii=False))
        return 0
    st = summary["steps"]
    print("EKEA run complete")
    print("  ingest   :", st["ingest"])
    print("  extract  :", {k: v for k, v in st["extract_register"].items() if k != "blocks_per_source"})
    print("  reconcile:", st.get("reconcile"))
    print("  trace    :", st["trace_gap_graph"])
    print("  specs    :", len(st["specify_plan"]["specs_generated"]), "work packages:", len(st["specify_plan"]["work_packages"]))
    if "verify" in st:
        print("  verify   :", st["verify"])
    print("  checkpoint:", st["checkpoint"])
    return 0


def cmd_status(args) -> int:
    s = _store(args)
    counts = s.counts()
    m = report.metrics(s)
    if args.json:
        print(json.dumps({"counts": counts, "metrics": m}, indent=1, ensure_ascii=False))
        return 0
    print(f"Project: {s.manifest.get('project', '(unnamed)')}   schema {s.manifest.get('schema_version')}   updated {s.manifest.get('updated_at')}")
    for k, v in counts.items():
        if v:
            print(f"  {k:<5} {v}")
    print("\nCoverage:")
    for k, v in m.items():
        if k.startswith("_"):
            continue
        pct = "unknown" if v["percent"] is None else f"{v['percent']}%"
        print(f"  {k:<36} {v['numerator']}/{v['denominator']}  ({pct})")
    return 0


def cmd_report(args) -> int:
    s = _store(args)
    matrix = trace.build_matrix(s)
    trace.write_matrix(s, matrix)
    finds = trace.findings(s, matrix)
    trace.register_gaps(s, finds)
    s.save()
    m = report.write_reports(s, graph.analyse(s), finds)
    print("Reports written to", os.path.join(s.root, "reports"))
    for k, v in m.items():
        if not k.startswith("_"):
            pct = "unknown" if v["percent"] is None else f"{v['percent']}%"
            print(f"  {k:<36} {v['numerator']}/{v['denominator']} ({pct})")
    return 0


def cmd_verify(args) -> int:
    s = _store(args)
    rec = verify.run_verification(s, independent=args.independent)
    print(f"{rec['id']}: {rec['result']} (independent={rec['independent']})")
    for c in rec["checks"]:
        print(f"  [{c['result']}] {c['check']}: {c['detail'][:160]}")
    return 0 if rec["result"] == "PASS" else 1


def cmd_export(args) -> int:
    s = _store(args)
    outs = export.export_all(s)
    for o in outs:
        print(os.path.relpath(o, s.root))
    return 0


def cmd_query(args) -> int:
    s = _store(args)
    rec = s.get(args.id)
    if not rec:
        print("not found", file=sys.stderr)
        return 1
    print(json.dumps(rec, indent=1, ensure_ascii=False))
    return 0


def cmd_search(args) -> int:
    s = _store(args)
    q = args.text.lower()
    n = 0
    for rec in s.all_records():
        hay = json.dumps({k: rec.get(k) for k in ("id", "name", "description", "statement")}, ensure_ascii=False).lower()
        if q in hay:
            print(rec["id"], "-", rec.get("name", "")[:100])
            n += 1
            if n >= args.limit:
                break
    return 0


def cmd_spec(args) -> int:
    s = _store(args)
    sp = spec_mod.generate_spec(s, args.req_id)
    s.save()
    print(f"{sp['spec_id']} ({sp['completeness']}) -> {sp['path']}")
    return 0


def cmd_work_package(args) -> int:
    s = _store(args)
    wp = spec_mod.generate_work_package(s, args.req_id, target_repo=args.repo or "")
    s.save()
    print(f"{wp['id']} [{wp['status']}] -> work-packages/{wp['id']}.json")
    return 0


def cmd_reconcile(args) -> int:
    s = _store(args)
    recs = ingest_path(s, args.file, project=s.manifest.get("project", ""))
    src = recs[0]
    stats = reconcile_file(s, os.path.abspath(args.file), src)
    s.save()
    print(json.dumps(stats, indent=1, ensure_ascii=False))
    return 0


def cmd_decide(args) -> int:
    s = _store(args)
    adr_id = s.ledger.allocate("ADR", "decision")
    rec = {"id": adr_id, "type": "ADR", "name": args.title, "description": args.text,
           "decision": args.text, "status": "ACCEPTED" if args.accepted else "PROPOSED",
           "current_status": "APPROVED" if args.accepted else "REGISTERED",
           "lifecycle_status": "APPROVED" if args.accepted else "REGISTERED",
           "verification_status": "UNVERIFIED", "created_at": now_iso()}
    s.put("ADR", rec)
    s.save()
    print(adr_id)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ekae", description="Universal Document-to-Architecture Engineering Protocol engine")
    p.add_argument("--root", default=DEFAULT_ROOT, help="knowledge store directory (default: engineering-knowledge)")
    p.add_argument("--version", action="version", version=f"ekae {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    sp = sub.add_parser("init", help="create a knowledge store")
    sp.add_argument("--project", default="")
    sp.set_defaults(func=cmd_init)

    sp = sub.add_parser("ingest", help="register and archive sources")
    sp.add_argument("paths", nargs="+")
    sp.add_argument("--project", default="")
    sp.set_defaults(func=cmd_ingest)

    sp = sub.add_parser("run", help="run the full pipeline over sources and optional existing registries")
    sp.add_argument("paths", nargs="*")
    sp.add_argument("--project", default="")
    sp.add_argument("--registry", action="append", help="existing registry JSON to reconcile (repeatable)")
    sp.add_argument("--max-specs", type=int, default=2000)
    sp.add_argument("--work-packages", type=int, default=0)
    sp.add_argument("--no-export", action="store_true")
    sp.add_argument("--no-verify", action="store_true")
    sp.add_argument("--label", default="")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_run)

    sp = sub.add_parser("status", help="show registry counts and coverage metrics")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_status)

    sp = sub.add_parser("report", help="rebuild traceability matrix, gaps and coverage reports")
    sp.set_defaults(func=cmd_report)

    sp = sub.add_parser("verify", help="run knowledge-base integrity verification")
    sp.add_argument("--independent", action="store_true")
    sp.set_defaults(func=cmd_verify)

    sp = sub.add_parser("export", help="export JSON/JSONL/YAML/CSV/SQL/graph")
    sp.set_defaults(func=cmd_export)

    sp = sub.add_parser("query", help="print one record by permanent ID")
    sp.add_argument("id")
    sp.set_defaults(func=cmd_query)

    sp = sub.add_parser("search", help="search records by text")
    sp.add_argument("text")
    sp.add_argument("--limit", type=int, default=25)
    sp.set_defaults(func=cmd_search)

    sp = sub.add_parser("spec", help="generate an engineering specification for a requirement")
    sp.add_argument("req_id")
    sp.set_defaults(func=cmd_spec)

    sp = sub.add_parser("work-package", help="generate a bounded work package for a requirement")
    sp.add_argument("req_id")
    sp.add_argument("--repo", default="")
    sp.set_defaults(func=cmd_work_package)

    sp = sub.add_parser("reconcile", help="reconcile an existing registry JSON file")
    sp.add_argument("file")
    sp.set_defaults(func=cmd_reconcile)

    sp = sub.add_parser("decide", help="register an architecture decision record")
    sp.add_argument("title")
    sp.add_argument("text")
    sp.add_argument("--accepted", action="store_true")
    sp.set_defaults(func=cmd_decide)
    return p


def main(argv: List[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv if argv is not None else sys.argv[1:])
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
