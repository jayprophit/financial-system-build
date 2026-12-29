"""Structured exports: Markdown, JSON, JSONL, YAML, CSV, SQL and graph formats
(protocol section 22). All exporters use only the standard library.
"""

from __future__ import annotations

import csv
import io
import json
import os
from typing import Iterable, List

from .ids import REGISTRIES
from .store import Store

EXPORT_DIR = "exports"


def export_json(store: Store) -> str:
    out = store.path(EXPORT_DIR, "knowledge-base.json")
    data = {
        "protocol_version": store.manifest.get("protocol_version"),
        "schema_version": store.manifest.get("schema_version"),
        "generated_from": store.root,
        "relationships": store.relationships,
        "registries": {REGISTRIES[p][0]: store.registry(REGISTRIES[p][0]) for p in REGISTRIES},
    }
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1, ensure_ascii=False)
    return out


def export_jsonl(store: Store) -> str:
    out = store.path(EXPORT_DIR, "records.jsonl")
    with open(out, "w", encoding="utf-8") as fh:
        for p in REGISTRIES:
            for rec in store.registry(REGISTRIES[p][0]).values():
                fh.write(json.dumps({"registry": p, **rec}, ensure_ascii=False) + "\n")
        for e in store.relationships:
            fh.write(json.dumps({"registry": "REL", **e}, ensure_ascii=False) + "\n")
    return out


def _scalar(v) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    s = str(v)
    if s == "" or any(c in s for c in ":#{}[],&*?|-<>=!%@`\"'\n") or s.strip() != s or s.lower() in ("true", "false", "null", "yes", "no"):
        return json.dumps(s, ensure_ascii=False)
    return s


def to_yaml(obj, indent: int = 0) -> str:
    pad = "  " * indent
    if isinstance(obj, dict):
        if not obj:
            return "{}"
        lines = []
        for k, v in obj.items():
            key = _scalar(k)
            if isinstance(v, (dict, list)) and v:
                lines.append(f"{pad}{key}:")
                lines.append(to_yaml(v, indent + 1))
            else:
                lines.append(f"{pad}{key}: {to_yaml_inline(v)}")
        return "\n".join(lines)
    if isinstance(obj, list):
        if not obj:
            return "[]"
        lines = []
        for item in obj:
            if isinstance(item, dict) and item:
                sub = to_yaml(item, indent + 1).split("\n")
                lines.append(f"{pad}- {sub[0].lstrip()}")
                lines.extend(sub[1:])
            elif isinstance(item, list) and item:
                lines.append(f"{pad}-")
                lines.append(to_yaml(item, indent + 1))
            else:
                lines.append(f"{pad}- {to_yaml_inline(item)}")
        return "\n".join(lines)
    return _scalar(obj)


def to_yaml_inline(v) -> str:
    if isinstance(v, dict):
        return "{}" if not v else to_yaml(v, 0).replace("\n", " ")
    if isinstance(v, list):
        return "[]" if not v else "[" + ", ".join(to_yaml_inline(x) for x in v) + "]"
    return _scalar(v)


def export_yaml(store: Store) -> str:
    out = store.path(EXPORT_DIR, "knowledge-base.yaml")
    data = {
        "protocol_version": store.manifest.get("protocol_version"),
        "schema_version": store.manifest.get("schema_version"),
        "registries": {REGISTRIES[p][0]: store.registry(REGISTRIES[p][0]) for p in REGISTRIES if store.registry(REGISTRIES[p][0])},
        "relationships_count": len(store.relationships),
    }
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(to_yaml(data) + "\n")
    return out


def _flatten(v) -> str:
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False)
    return "" if v is None else str(v)


def export_csv(store: Store) -> List[str]:
    outs = []
    columns = ["id", "name", "type", "category", "evidence_class", "confidence", "lifecycle_status",
               "verification_status", "acceptance_status", "priority", "source_refs", "legacy_ids", "description"]
    for p in ("REQ", "BLK", "SRC", "TST", "GAP", "EVD", "VRF", "WPK"):
        reg = store.registry(REGISTRIES[p][0])
        if not reg:
            continue
        path = store.path(EXPORT_DIR, f"{REGISTRIES[p][0]}.csv")
        with open(path, "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(columns)
            for rec in reg.values():
                w.writerow([_flatten(rec.get(c, "")) for c in columns])
        outs.append(path)
    path = store.path(EXPORT_DIR, "relationships.csv")
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "src", "rel", "dst", "evidence", "verification_status"])
        for e in store.relationships:
            w.writerow([e["id"], e["src"], e["rel"], e["dst"], e.get("evidence", ""), e.get("verification_status", "")])
    outs.append(path)
    for p in ("REQ", "BLK"):
        path = store.path(EXPORT_DIR, f"{REGISTRIES[p][0]}.jsonl")
        with open(path, "w", encoding="utf-8") as fh:
            for rec in store.registry(REGISTRIES[p][0]).values():
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        outs.append(path)
    return outs


def _sql_value(v) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, (int, float)):
        return str(v)
    s = json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else str(v)
    return "'" + s.replace("'", "''") + "'"


def export_sql(store: Store) -> str:
    out = store.path(EXPORT_DIR, "knowledge-base.sql")
    cols = {
        "records": ["id", "registry", "name", "type", "category", "evidence_class", "confidence",
                    "lifecycle_status", "verification_status", "acceptance_status", "priority",
                    "description", "json"],
        "relationships": ["id", "src", "rel", "dst", "evidence", "verification_status"],
        "sources": ["id", "name", "source_type", "processing_status", "checksum", "extraction_coverage", "origin"],
    }
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("-- EKEA SQL export (SQLite compatible)\n")
        fh.write("CREATE TABLE IF NOT EXISTS records (id TEXT PRIMARY KEY, registry TEXT, name TEXT, type TEXT, category TEXT, "
                 "evidence_class TEXT, confidence TEXT, lifecycle_status TEXT, verification_status TEXT, acceptance_status TEXT, "
                 "priority TEXT, description TEXT, json TEXT);\n")
        fh.write("CREATE TABLE IF NOT EXISTS relationships (id TEXT PRIMARY KEY, src TEXT, rel TEXT, dst TEXT, evidence TEXT, verification_status TEXT);\n")
        fh.write("CREATE TABLE IF NOT EXISTS sources (id TEXT PRIMARY KEY, name TEXT, source_type TEXT, processing_status TEXT, checksum TEXT, extraction_coverage TEXT, origin TEXT);\n")
        for p in REGISTRIES:
            for rec in store.registry(REGISTRIES[p][0]).values():
                vals = [rec.get("id"), p, rec.get("name"), rec.get("type", p), rec.get("category"),
                        rec.get("evidence_class") or rec.get("classification"), rec.get("confidence"),
                        rec.get("lifecycle_status") or rec.get("processing_status"),
                        rec.get("verification_status"), rec.get("acceptance_status"), rec.get("priority"),
                        rec.get("description"), rec]
                fh.write("INSERT OR REPLACE INTO records VALUES (" + ", ".join(_sql_value(v) for v in vals) + ");\n")
        for e in store.relationships:
            fh.write("INSERT OR REPLACE INTO relationships VALUES (" + ", ".join(
                _sql_value(e.get(c)) for c in cols["relationships"]) + ");\n")
        for s in store.registry("sources").values():
            fh.write("INSERT OR REPLACE INTO sources VALUES (" + ", ".join(
                _sql_value(s.get(c)) for c in cols["sources"]) + ");\n")
    return out


def export_graph(store: Store) -> List[str]:
    outs = []
    # Mermaid
    lines = ["graph LR"]
    short = {}
    for i, rec in enumerate(r for r in store.all_records() if r.get("id", "").split("-")[0] in ("BLK", "REQ", "SRC", "GAP", "VRF", "WPK", "EVD")):
        short[rec["id"]] = rec["id"].replace("-", "_")
    for e in store.relationships:
        if e["src"] in short and e["dst"] in short:
            lines.append(f"  {short[e['src']]} -->|{e['rel']}| {short[e['dst']]}")
    p = store.path("knowledge-graphs", "graph.mmd")
    with open(p, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines[:4000]) + "\n")
    outs.append(p)
    # Graphviz DOT
    dlines = ["digraph ekea {", "  rankdir=LR;", "  node [shape=box, fontsize=10];"]
    for rid, s in short.items():
        dlines.append(f'  "{s}" [label="{rid}"];')
    for e in store.relationships:
        if e["src"] in short and e["dst"] in short:
            dlines.append(f'  "{short[e["src"]]}" -> "{short[e["dst"]]}" [label="{e["rel"]}"];')
    dlines.append("}")
    p2 = store.path("knowledge-graphs", "graph.dot")
    with open(p2, "w", encoding="utf-8") as fh:
        fh.write("\n".join(dlines[:6000]) + "\n")
    outs.append(p2)
    return outs


def export_all(store: Store) -> List[str]:
    os.makedirs(store.path(EXPORT_DIR), exist_ok=True)
    outs = [export_json(store), export_jsonl(store), export_yaml(store), export_sql(store)]
    outs += export_csv(store)
    outs += export_graph(store)
    return outs
