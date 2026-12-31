#!/usr/bin/env python3
"""WP-AUDIT-02: static implementation/test traceability candidates.

This is a *deterministic lexical candidate mapper*. It never claims that a
requirement is implemented or tested: every link it emits carries
"basis": "lexical_candidate_unverified". Existing registry links
(implementation_refs from the ekae store, surfaced in requirements-audit.json)
are preserved as the authoritative links.

Inputs:
  - knowledge/financial-system/requirements-audit.json  (WP-AUDIT-01 output)
  - financial_system/*.py                               (source symbols via AST)
  - tests/*.py, tests_app/*.py                          (test functions via AST)

Output:
  knowledge/financial-system/traceability-map.json

Usage:
    python3 scripts/traceability_audit.py --out knowledge/financial-system/traceability-map.json
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIT = os.path.join(ROOT, "knowledge", "financial-system", "requirements-audit.json")

STOP = {
    "that", "this", "with", "from", "into", "have", "must", "shall", "will", "should",
    "system", "where", "when", "which", "there", "their", "them", "then", "than",
    "each", "also", "only", "such", "been", "being", "does", "dont", "cannot",
    "provides", "provide", "supported", "support", "supports", "required", "require",
    "requires", "using", "used", "uses", "over", "under", "between", "within", "without",
    "allow", "allows", "allowed", "ensure", "ensures", "make", "makes", "made",
    "based", "including", "include", "includes", "other", "more", "most", "some",
    "user", "users", "feature", "features", "ability", "able", "need", "needs",
    "source", "sources", "proposed", "implementation", "supporting", "requirement",
    "approved", "validation", "requires",
}


def tokens(text: str) -> set:
    words = re.findall(r"[a-z][a-z0-9]{2,}", (text or "").lower())
    return {w for w in words if len(w) >= 4 and w not in STOP}


def split_identifier(name: str) -> set:
    parts = re.split(r"[^A-Za-z0-9]+|(?<=[a-z0-9])(?=[A-Z])", name or "")
    return tokens(" ".join(parts))


def _first_doc(node) -> str:
    try:
        return (ast.get_docstring(node) or "").split("\n")[0]
    except Exception:
        return ""


def scan_symbols(base: str, prefix: str) -> list:
    out = []
    directory = os.path.join(ROOT, base)
    if not os.path.isdir(directory):
        return out
    for fn in sorted(os.listdir(directory)):
        if not fn.endswith(".py"):
            continue
        path = os.path.join(directory, fn)
        with open(path, encoding="utf-8") as fh:
            src = fh.read()
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        rel = base + "/" + fn
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if isinstance(node, ast.ClassDef):
                    for sub in node.body:
                        if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)) and not sub.name.startswith("_"):
                            out.append({"symbol": prefix + node.name + "." + sub.name, "file": rel,
                                        "line": sub.lineno, "doc": _first_doc(sub)[:160],
                                        "kind": "method"})
                if not node.name.startswith("_"):
                    out.append({"symbol": prefix + node.name, "file": rel, "line": node.lineno,
                                "doc": _first_doc(node)[:160],
                                "kind": "class" if isinstance(node, ast.ClassDef) else "function"})
    return out


def scan_tests(base: str) -> list:
    out = []
    directory = os.path.join(ROOT, base)
    if not os.path.isdir(directory):
        return out
    for fn in sorted(os.listdir(directory)):
        if not (fn.startswith("test_") and fn.endswith(".py")):
            continue
        if fn == "test_freshness.py":
            # the freshness gate mutates nothing but must not alter the discovery count it checks
            continue
        path = os.path.join(directory, fn)
        with open(path, encoding="utf-8") as fh:
            src = fh.read()
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        mod = fn[:-3]
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                out.append({"test_id": mod + "." + node.name, "file": base + "/" + fn,
                            "line": node.lineno, "doc": _first_doc(node)[:160]})
            elif isinstance(node, ast.ClassDef):
                for sub in node.body:
                    if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)) and sub.name.startswith("test_"):
                        out.append({"test_id": mod + "." + node.name + "." + sub.name,
                                    "file": base + "/" + fn, "line": sub.lineno,
                                    "doc": _first_doc(sub)[:160]})
    return out


def _index(entries, key, doc_key="doc"):
    idx = []
    for e in entries:
        toks = set()
        for part in str(e[key]).replace(".", " ").replace("/", " ").split():
            toks |= split_identifier(part)
        toks |= tokens(e.get(doc_key, ""))
        idx.append((e, toks))
    return idx


def build_map(threshold: int = 2, top: int = 3) -> dict:
    with open(AUDIT, encoding="utf-8") as fh:
        audit = json.load(fh)
    symbols = scan_symbols("financial_system", "")
    tests = scan_tests("tests") + scan_tests("tests_app")
    sym_idx = _index(symbols, "symbol")
    test_idx = _index(tests, "test_id")
    rows = []
    for r in audit["records"]:
        rtoks = tokens(r.get("statement", ""))
        sc = sorted(((len(rtoks & t), e) for e, t in sym_idx), key=lambda x: (-x[0], x[1]["symbol"]))
        tc = sorted(((len(rtoks & t), e) for e, t in test_idx), key=lambda x: (-x[0], x[1]["test_id"]))
        sym_hits = [{"symbol": e["symbol"], "file": e["file"], "line": e["line"], "score": n}
                    for n, e in sc if n >= threshold][:top]
        test_hits = [{"test_id": e["test_id"], "file": e["file"], "line": e["line"], "score": n}
                     for n, e in tc if n >= threshold][:top]
        rows.append({
            "id": r["id"],
            "classification": r["classification"],
            "lifecycle_status": r["lifecycle_status"],
            "registry_implementation_symbols": r.get("implementation_symbols", []),
            "registry_tests": r.get("tests", 0),
            "candidate_symbols": sym_hits,
            "candidate_tests": test_hits,
            "basis": "lexical_candidate_unverified",
        })
    src_count = sum(1 for r in rows if r["classification"] == "source_defined")
    return {
        "schema": "financial-system.traceability-map/v1",
        "method": "deterministic lexical overlap (>=%d informative tokens) between requirement statement "
                  "and symbol/test identifiers+docstrings; candidates only, not evidence" % threshold,
        "inventory": {
            "requirements_total": len(rows),
            "source_defined": src_count,
            "proposed": sum(1 for r in rows if r["classification"] == "proposed"),
            "documented_fact": sum(1 for r in rows if r["classification"] == "documented_fact"),
            "source_symbols_scanned": len(symbols),
            "tests_discovered": len(tests),
            "tests_executed_evidence": 0,
        },
        "summary": {
            "registry_linked_implementation": sum(1 for r in rows if r["registry_implementation_symbols"]),
            "with_candidate_symbols": sum(1 for r in rows if r["candidate_symbols"]),
            "with_candidate_tests": sum(1 for r in rows if r["candidate_tests"]),
            "with_any_candidate": sum(1 for r in rows if r["candidate_symbols"] or r["candidate_tests"]),
            "without_any_candidate": sum(1 for r in rows if not r["candidate_symbols"] and not r["candidate_tests"]),
            "independently_accepted": 0,
        },
        "records": rows,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=os.path.join(ROOT, "knowledge", "financial-system", "traceability-map.json"))
    ap.add_argument("--threshold", type=int, default=2)
    args = ap.parse_args(argv)
    m = build_map(threshold=args.threshold)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(m, fh, indent=1, ensure_ascii=False, sort_keys=True)
        fh.write("\n")
    print(json.dumps({"inventory": m["inventory"], "summary": m["summary"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
