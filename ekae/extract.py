"""Deep information extraction (protocol section 4).

Turns extracted source text into candidate items with exact locators
(section heading, line range) and a provisional classification. Registration
later assigns permanent IDs. Extraction NEVER executes source content.
"""

from __future__ import annotations

import ast
import re
from typing import Dict, List, Optional, Tuple

MODAL_RE = re.compile(r"\b(must\s+not|must|shall\s+not|shall|should\s+not|should|is\s+required\s+to|are\s+required\s+to|is\s+required|are\s+required|needs?\s+to|will\s+need\s+to|ought\s+to)\b", re.I)
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[])(?!(?:e\.g|i\.e|etc|vs|Dr|Mr|Mrs|Ms|No|Fig|v\d)\.)", re.I)
HEADING_MD = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
BULLET = re.compile(r"^\s*(?:[-*+•]|\d+[.)])\s+(.*\S)\s*$")
FENCE = re.compile(r"^\s*```")
TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?\s*$")


ABBREV_END = re.compile(r"(?:\b(?:e\.g|i\.e|etc|vs|Dr|Mr|Mrs|Ms|No|Fig|St|approx|cf|al)|\bv\d+)\.$", re.I)


def split_sentences(text: str) -> List[str]:
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    parts = SENT_SPLIT.split(text)
    merged: List[str] = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        if merged and ABBREV_END.search(merged[-1]):
            merged[-1] = merged[-1] + " " + p
        else:
            merged.append(p)
    return merged


def extract_sections(text: str, source_type: str) -> List[dict]:
    """Split into sections carrying heading path and 1-based line range."""
    lines = text.splitlines()
    sections: List[dict] = []
    current = {"heading": "(document)", "level": 0, "path": [], "start": 1, "lines": []}

    def flush(end_line: int):
        if any(l.strip() for l in current["lines"]):
            sections.append({
                "heading": current["heading"],
                "heading_path": list(current["path"]),
                "level": current["level"],
                "line_start": current["start"],
                "line_end": end_line,
                "text": "\n".join(current["lines"]),
            })

    in_fence = False
    for i, line in enumerate(lines, 1):
        if FENCE.match(line):
            in_fence = not in_fence
        m = None if in_fence else HEADING_MD.match(line)
        if m:
            flush(i - 1)
            level = len(m.group(1))
            title = m.group(2).strip()
            current = {"heading": title, "level": level, "path": [title], "start": i, "lines": []}
            continue
        current["lines"].append(line)
    flush(len(lines))
    if not sections and text.strip():
        sections.append({"heading": "(document)", "heading_path": [], "level": 0,
                         "line_start": 1, "line_end": max(1, len(lines)), "text": text})
    return sections


def _item(kind: str, text: str, **kw) -> dict:
    text = re.sub(r"\s+", " ", text).strip()
    base = {
        "kind": kind,
        "text": text,
        "normalized": normalize(text),
        "confidence": kw.get("confidence", "MEDIUM"),
        "confidence_basis": kw.get("confidence_basis", "keyword-based extraction from source text"),
        "flags": kw.get("flags", []),
        "compound_parent": kw.get("compound_parent"),
        "section": kw.get("section", ""),
        "line_start": kw.get("line_start"),
        "line_end": kw.get("line_end"),
        "evidence_class": kw.get("evidence_class", ""),
        "block_type": kw.get("block_type", ""),
        "extra": kw.get("extra", {}),
    }
    return base


def normalize(text: str) -> str:
    t = text.lower()
    t = re.sub(r"`|\*\*|__", "", t)
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _strip_bullet(text: str) -> str:
    m = BULLET.match(text)
    return m.group(1).strip() if m else text.strip()


def _decompose_requirement(sentence: str) -> List[str]:
    """Split a compound requirement into atomic, individually testable units.
    Returns list of atomic sentence strings (first is the head clause)."""
    s = sentence.strip().rstrip(".")
    m = MODAL_RE.search(s)
    if not m:
        return [sentence.strip()]
    subject = s[: m.start()].strip()
    modal = re.sub(r"\s+", " ", m.group(1).lower())
    pred = s[m.end():].strip()
    # modal normalisation for derived clauses
    modal_norm = "must not" if modal.endswith("not") and modal.startswith("must") else \
                 "shall not" if modal.endswith("not") and modal.startswith("shall") else \
                 "should not" if modal.endswith("not") and modal.startswith("should") else \
                 "must" if modal.startswith("must") else \
                 "shall" if modal.startswith("shall") else \
                 "should" if modal.startswith("should") else modal

    clauses: List[str] = []
    # semicolon-separated independent clauses ("...; the API must be versioned")
    if ";" in pred:
        semi = [x.strip() for x in pred.split(";") if x.strip()]
        if len(semi) > 1:
            for j, part in enumerate(semi):
                if j == 0:
                    clauses.append(f"{subject} {modal} {part}")
                elif MODAL_RE.search(part):
                    clauses.append(part[:1].upper() + part[1:])
                else:
                    clauses.append(f"{subject} {modal_norm} {part}")
            pred = ""
    # "with <list>" -> head clause + each list element as its own requirement
    with_split = re.split(r"\s+with\s+", pred, maxsplit=1, flags=re.I)
    tails: List[str] = []
    if len(with_split) == 2 and "," in with_split[1] or (len(with_split) == 2 and re.search(r"\band\b", with_split[1], re.I)):
        if len(with_split) == 2 and ("," in with_split[1] or re.search(r"\band\b", with_split[1], re.I)):
            head_pred = with_split[0]
            tail = with_split[1]
            parts = [p.strip() for p in re.split(r",\s*|\s+and\s+", tail) if p.strip()]
            tails = [p for p in parts if len(p.split()) >= 2]
            pred = head_pred
    # "X and Y" in the main predicate (verb phrases)
    if not pred:
        return _dedupe_clauses(clauses) or [sentence.strip()]
    and_parts = re.split(r"\s+and\s+(?=(?:support|provide|ensure|allow|enable|store|sync|use|have|be|include|offer|expose|run|handle|encrypt|validate|resolve|recover|display|show|send|receive|persist|back\s?up|authenticate|authorise|authorize|log|monitor|detect|prevent|limit|schedule|manage|create|update|delete|read|write)\b)", pred, flags=re.I)
    if len(and_parts) > 1 and all(len(p.split()) >= 2 for p in and_parts):
        for p in and_parts:
            clauses.append(f"{subject} {modal} {p.strip()}")
    else:
        clauses.append(f"{subject} {modal} {pred}".strip())
    for t in tails:
        # remove leading article for nicer phrasing but keep meaning
        clause = f"{subject} {modal_norm} support {t}" if not re.match(r"(provide|ensure|allow|enable|support|be|have)\b", t, re.I) else f"{subject} {modal_norm} {t}"
        clauses.append(clause)
    return _dedupe_clauses(clauses) or [sentence.strip()]


def _dedupe_clauses(clauses: List[str]) -> List[str]:
    out, seen = [], set()
    for c in clauses:
        c = re.sub(r"\s+", " ", c).strip()
        key = normalize(c)
        if key and key not in seen and len(c.split()) >= 4:
            seen.add(key)
            out.append(c)
    return out


def parse_python_symbols(text: str) -> List[dict]:
    out: List[dict] = []
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return out
    lines = text.splitlines()

    def visit(node, scope=""):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = f"{scope}{child.name}"
                out.append({
                    "symbol": child.name, "qualname": name, "symbol_type": "function",
                    "line_start": child.lineno, "line_end": getattr(child, "end_lineno", child.lineno),
                    "docstring": ast.get_docstring(child) or "",
                    "signature": _sig(child),
                })
                visit(child, scope=name + ".")
            elif isinstance(child, ast.ClassDef):
                name = f"{scope}{child.name}"
                out.append({
                    "symbol": child.name, "qualname": name, "symbol_type": "class",
                    "line_start": child.lineno, "line_end": getattr(child, "end_lineno", child.lineno),
                    "docstring": ast.get_docstring(child) or "", "signature": f"class {child.name}",
                })
                visit(child, scope=name + ".")
            else:
                visit(child, scope)
    visit(tree)
    return out


def _sig(fn) -> str:
    try:
        args = [a.arg for a in fn.args.args]
        return f"{fn.name}({', '.join(args)})"
    except Exception:  # noqa: BLE001
        return fn.name


CODE_PATTERNS = [
    (re.compile(r"^\s*(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\(([^)]*)\)"), "function"),
    (re.compile(r"^\s*(?:export\s+)?class\s+([A-Za-z_$][\w$]*)(?:\s+extends\s+[\w$.]+)?"), "class"),
    (re.compile(r"^\s*(?:public|private|protected)?\s*(?:static\s+)?(?:async\s+)?([A-Za-z_][\w]*)\s*\([^)]*\)\s*\{\s*$"), "method"),
    (re.compile(r"^\s*(?:pub\s+)?fn\s+([A-Za-z_][\w]*)"), "function"),
    (re.compile(r"^\s*func\s+(?:\([^)]*\)\s*)?([A-Za-z_][\w]*)"), "function"),
    (re.compile(r"^\s*def\s+([A-Za-z_][\w]*)"), "function"),
]


def parse_generic_symbols(text: str) -> List[dict]:
    out = []
    for i, line in enumerate(text.splitlines(), 1):
        for pat, stype in CODE_PATTERNS:
            m = pat.match(line)
            if m:
                out.append({"symbol": m.group(1), "qualname": m.group(1), "symbol_type": stype,
                            "line_start": i, "line_end": i, "docstring": "", "signature": line.strip()[:160]})
                break
    return out


REQ_HINT = re.compile(r"\b(must|shall|should|required|require|needs? to|will need)\b", re.I)
QUESTION_RE = re.compile(r"^\s*(?:open question|unresolved|question|q)\s*[:\-]|\?\s*$", re.I)
RISK_RE = re.compile(r"^\s*(?:[-*]\s*)?(?:risk|threat|failure mode|hazard)\s*[:\-]", re.I)
CONSTRAINT_RE = re.compile(r"^\s*(?:[-*]\s*)?(?:constraint|limitation|non-goal|out of scope)\s*[:\-]", re.I)
ASSUMP_RE = re.compile(r"^\s*(?:[-*]\s*)?assumption\s*[:\-]", re.I)
DECISION_RE = re.compile(r"^\s*(?:[-*]\s*)?(?:decision|adr)\s*[:\-]", re.I)
TEST_RE = re.compile(r"\b(test|verify|verification|assert|benchmark|acceptance criteria)\b", re.I)


def extract_from_text(text: str, source: dict) -> List[dict]:
    """Extract candidate items from a text document (markdown/text/docx/html)."""
    items: List[dict] = []
    stype = source.get("source_type", "text")
    sections = extract_sections(text, stype)
    # document-level concept
    head = sections[0]["heading"] if sections else "(document)"
    if head and head != "(document)":
        items.append(_item("concept", head, section=head, line_start=sections[0]["line_start"],
                           line_end=sections[0]["line_start"], block_type="Concept",
                           confidence="HIGH", confidence_basis="document heading"))

    for sec in sections:
        heading = sec["heading"]
        lines = sec["text"].splitlines()
        base_line = sec["line_start"] + (1 if heading != "(document)" else 0)
        if heading and heading != "(document)":
            items.append(_item("concept", heading, section=heading, line_start=sec["line_start"],
                               line_end=sec["line_start"], block_type="Concept",
                               confidence="HIGH", confidence_basis="section heading"))
        in_fence = False
        fence_buf: List[str] = []
        fence_start = 0
        for idx, line in enumerate(lines, 0):
            lineno = sec["line_start"] + idx + (1 if heading != "(document)" else 0)
            stripped = line.strip()
            if FENCE.match(line):
                if in_fence:
                    code_text = "\n".join(fence_buf)
                    items.append(_item("code_block", code_text[:4000], section=heading, line_start=fence_start,
                                       line_end=lineno, block_type="Implementation",
                                       confidence="HIGH", confidence_basis="fenced code block",
                                       evidence_class="EXISTING_IMPLEMENTATION",
                                       extra={"language": "", "symbols": _symbol_names(code_text)}))
                    fence_buf = []
                else:
                    fence_start = lineno
                in_fence = not in_fence
                continue
            if in_fence:
                fence_buf.append(line)
                continue
            if not stripped:
                continue
            if TABLE_SEP.match(stripped):
                continue
            if stripped.startswith("|") and stripped.endswith("|"):
                cells = [c.strip() for c in stripped.strip("|").split("|")]
                if any(cells):
                    items.append(_item("data_row", " | ".join(cells), section=heading, line_start=lineno,
                                       line_end=lineno, block_type="DataModel", evidence_class="DOCUMENTED_FACT",
                                       confidence="HIGH", confidence_basis="table row in source",
                                       extra={"cells": cells}))
                continue
            bm = BULLET.match(line)
            if bm:
                body = bm.group(1).strip()
                _classify_sentence(body, heading, lineno, lineno, items, source, bullet=True)
                continue
            # heading-like plain lines are already sectioned; treat paragraphs
            for sent in split_sentences(line):
                _classify_sentence(sent, heading, lineno, lineno, items, source, bullet=False)
    return items


def _symbol_names(code: str) -> List[str]:
    names = []
    try:
        for s in parse_python_symbols(code):
            names.append(s["qualname"])
    except Exception:  # noqa: BLE001
        pass
    if not names:
        for s in parse_generic_symbols(code):
            names.append(s["qualname"])
    return names[:40]


def _classify_sentence(sent: str, heading: str, lstart: int, lend: int, items: List[dict], source: dict, bullet: bool) -> None:
    s = sent.strip()
    if len(s) < 8 or not re.search(r"[A-Za-z]", s):
        return
    if RISK_RE.match(s):
        items.append(_item("risk", _strip_bullet(s), section=heading, line_start=lstart, line_end=lend,
                           block_type="Risk", evidence_class="DOCUMENTED_FACT",
                           confidence="MEDIUM", confidence_basis="explicit risk statement"))
        return
    if CONSTRAINT_RE.match(s):
        items.append(_item("constraint", _strip_bullet(s), section=heading, line_start=lstart, line_end=lend,
                           block_type="Constraint", evidence_class="DOCUMENTED_FACT",
                           confidence="MEDIUM", confidence_basis="explicit constraint statement"))
        return
    if ASSUMP_RE.match(s):
        items.append(_item("assumption", _strip_bullet(s), section=heading, line_start=lstart, line_end=lend,
                           block_type="Assumption", evidence_class="ASSUMPTION",
                           confidence="LOW", confidence_basis="explicit assumption statement"))
        return
    if DECISION_RE.match(s):
        items.append(_item("decision", _strip_bullet(s), section=heading, line_start=lstart, line_end=lend,
                           block_type="DesignDecision", evidence_class="DESIGN_DECISION",
                           confidence="HIGH", confidence_basis="explicit decision statement"))
        return
    if QUESTION_RE.search(s) and len(s) < 300:
        items.append(_item("question", _strip_bullet(s), section=heading, line_start=lstart, line_end=lend,
                           block_type="Gap", evidence_class="UNKNOWN",
                           confidence="LOW", confidence_basis="open question in source"))
        return
    if REQ_HINT.search(s):
        atomics = _decompose_requirement(s)
        compound = len(atomics) > 1
        modal = MODAL_RE.search(s)
        modal_word = (modal.group(1).lower() if modal else "")
        for i, atomic in enumerate(atomics):
            items.append(_item(
                "requirement", atomic, section=heading, line_start=lstart, line_end=lend,
                block_type="Requirement",
                confidence="HIGH" if modal_word in ("must", "shall", "must not", "shall not", "is required", "are required", "is required to", "are required to") else "MEDIUM",
                confidence_basis=f"modal keyword '{modal_word}' in sentence",
                compound_parent=s if compound else None,
                flags=(["COMPOUND_SPLIT"] if compound else []) + (["PROPOSED_SUPPORTING"] if i > 0 and compound else []),
                extra={"modal": modal_word, "original_text": s, "atomic_index": i,
                       "derived": i > 0, "heading": heading},
            ))
        return
    if bullet:
        items.append(_item("capability", _strip_bullet(s), section=heading, line_start=lstart, line_end=lend,
                           block_type=("Test" if TEST_RE.search(s) else "Capability"),
                           evidence_class="DOCUMENTED_FACT", confidence="MEDIUM",
                           confidence_basis="bullet item in source"))
        return
    # plain sentences with domain keywords become knowledge/capability hints
    if re.search(r"\b(must|shall|require|should)\b", heading, re.I) and len(s) > 20:
        items.append(_item("requirement", s, section=heading, line_start=lstart, line_end=lend,
                           block_type="Requirement", confidence="LOW",
                           confidence_basis="requirement section heading without modal verb",
                           extra={"modal": "", "original_text": s, "atomic_index": 0, "derived": False}))
        return
    if len(s.split()) >= 4 and re.search(r"\b(is|are|provides?|supports?|implements?|consists?|defines?|enables?|allows?)\b", s, re.I):
        items.append(_item("knowledge", s, section=heading, line_start=lstart, line_end=lend,
                           block_type="Concept", evidence_class="DOCUMENTED_FACT",
                           confidence="LOW", confidence_basis="declarative sentence; informational"))
        return


def extract_from_code(text: str, source: dict) -> List[dict]:
    items: List[dict] = []
    symbols = parse_python_symbols(text) if (source.get("original_filename", "").endswith(".py")) else parse_generic_symbols(text)
    for sym in symbols:
        kind = "function" if sym["symbol_type"] == "function" else "component"
        btype = "Function" if sym["symbol_type"] == "function" else "Component"
        desc = sym.get("docstring") or f"{sym['symbol_type']} `{sym['qualname']}` defined in {source.get('name','source')}"
        items.append(_item(kind, desc, section=f"symbol {sym['qualname']}", line_start=sym["line_start"],
                           line_end=sym["line_end"], block_type=btype, evidence_class="EXISTING_IMPLEMENTATION",
                           confidence="HIGH", confidence_basis="source-code symbol (implementation exists; untested unless a test refers to it)",
                           extra={"symbol": sym["symbol"], "qualname": sym["qualname"], "symbol_type": sym["symbol_type"],
                                  "signature": sym.get("signature", ""), "docstring": sym.get("docstring", "")}))
    return items


def extract_from_json(data_text: str, source: dict) -> List[dict]:
    """Structured JSON: record top-level keys as data items, and detect embedded
    requirement-like records (req_id/requirements/name+description)."""
    items: List[dict] = []
    try:
        obj = __import__("json").loads(data_text)
    except Exception:  # noqa: BLE001
        return items
    fname = source.get("name", "json")
    if isinstance(obj, dict) and isinstance(obj.get("requirements"), list):
        for i, r in enumerate(obj["requirements"], 1):
            if not isinstance(r, dict):
                continue
            legacy = r.get("req_id") or r.get("id") or ""
            text = r.get("description") or r.get("statement") or r.get("acceptance") or r.get("name") or ""
            items.append(_item("requirement", text, section=f"requirements[{i}]", line_start=i, line_end=i,
                               block_type="Requirement", evidence_class="USER_DEFINED_REQUIREMENT",
                               confidence="HIGH", confidence_basis="structured requirement registry record",
                               extra={"legacy_id": legacy, "legacy_name": r.get("name", ""),
                                      "legacy_status": r.get("ladder_state") or r.get("status") or "",
                                      "legacy_evidence_class": r.get("evidence_class", ""),
                                      "legacy_dependencies": r.get("dependencies", []),
                                      "legacy_acceptance": r.get("acceptance", ""),
                                      "parent_system": r.get("parent", ""), "engine": r.get("engine", "")}))
        return items
    if isinstance(obj, dict):
        for k, v in list(obj.items())[:50]:
            vtype = type(v).__name__
            if isinstance(v, (list, dict)):
                summary = f"key `{k}` ({vtype}, {len(v)} entries) in {fname}"
            else:
                summary = f"`{k}` = {str(v)[:200]}"
            items.append(_item("data", summary, section=f"key {k}", line_start=1, line_end=1,
                               block_type="DataModel", evidence_class="DOCUMENTED_FACT",
                               confidence="MEDIUM", confidence_basis="structured JSON content"))
    return items


def extract_from_data_text(text: str, source: dict) -> List[dict]:
    stype = source.get("source_type", "")
    if stype in ("csv", "tsv"):
        lines = [l for l in text.splitlines() if l.strip()]
        items = []
        if not lines:
            return items
        sep = r"\s*\|\s*" if "|" in lines[0] else ("\t" if "\t" in lines[0] else r"\s*,\s*")
        header_cells = [c.strip().lower() for c in re.split(sep, lines[0])]
        is_test_plan = any("test" in c for c in header_cells) and any(
            c in header_cells for c in ("result", "executed", "status", "suite"))
        if is_test_plan:
            for i, row in enumerate(lines[1:], 2):
                cells = [c.strip() for c in re.split(sep, row)]
                rec = dict(zip(header_cells, cells))
                tid = rec.get("test_id") or rec.get("id") or f"row {i}"
                desc = (f"Planned test {tid}: {rec.get('requirement') or rec.get('name') or row} "
                        f"(suite: {rec.get('suite', 'unspecified')})")
                items.append(_item("test", desc, section="test plan", line_start=i, line_end=i,
                                   block_type="Test", evidence_class="USER_DEFINED_REQUIREMENT",
                                   confidence="MEDIUM", confidence_basis="test plan row in source data",
                                   extra={"test_ref": tid, "planned_result": rec.get("result", "NOT_RUN"),
                                          "executed": str(rec.get("executed", "false")).lower() == "true",
                                          "suite": rec.get("suite", "")}))
            return items
        items.append(_item("data", f"dataset `{source.get('name')}` with header: {lines[0][:200]}",
                           section="header", line_start=1, line_end=1, block_type="DataModel",
                           evidence_class="DOCUMENTED_FACT", confidence="HIGH",
                           confidence_basis="CSV header row", extra={"rows": len(lines) - 1, "header": lines[0]}))
        for i, row in enumerate(lines[1:6], 2):
            items.append(_item("data", row[:300], section="row", line_start=i, line_end=i,
                               block_type="DataModel", evidence_class="DOCUMENTED_FACT",
                               confidence="LOW", confidence_basis="data row sample"))
        return items
    if stype in ("yaml", "toml", "config"):
        items = []
        for i, line in enumerate(text.splitlines(), 1):
            m = re.match(r"^\s*([A-Za-z_][\w.\-]*)\s*[:=]\s*(.*)$", line)
            if m:
                items.append(_item("configuration", f"`{m.group(1)}` = {m.group(2).strip()[:200]}",
                                   section="config", line_start=i, line_end=i, block_type="Configuration",
                                   evidence_class="DOCUMENTED_FACT", confidence="MEDIUM",
                                   confidence_basis="configuration key/value line", extra={"key": m.group(1)}))
        return items
    return []


def extract_source(store, source: dict) -> List[dict]:
    """Dispatch on source type and write extracted items to extracted/items.jsonl."""
    if not source.get("extraction_path"):
        return []
    text_path = store.path(source["extraction_path"])
    with open(text_path, encoding="utf-8") as fh:
        text = fh.read()
    stype = source.get("source_type", "text")
    if stype == "code":
        items = extract_from_code(text, source)
    elif stype == "json":
        items = extract_from_json(text, source)
        if not items:
            items = extract_from_data_text(text, source)
    elif stype in ("csv", "tsv", "yaml", "toml", "config", "xml", "log", "sql", "jsonl"):
        items = extract_from_data_text(text, source)
        if not items:
            items = extract_from_text(text, source)
    elif stype in ("markdown", "text", "html", "docx", "pdf"):
        items = extract_from_text(text, source)
    else:
        items = []
    for it in items:
        it["source_id"] = source["id"]
        it["source_type"] = stype
    return items
