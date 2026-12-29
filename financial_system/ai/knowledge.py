"""Extractive retrieval over the documents derived from the analysed AI chat feeds.

Documents indexed:
  * sources/*.md   — the Genesis Financial Intelligence handoff, the absorbed
    "Financial AI System Build" conversation, the derived financial-system
    specification, accounting controls (created from the analysed chat feeds)
  * knowledge/financial-system/specifications/*.md — specifications generated
    from those sources by the architecture pipeline

This is deterministic TF-IDF retrieval with citations. It is NOT a generative
LLM: answers are extracts from the documents, with the document and heading
they came from.
"""

from __future__ import annotations

import math
import os
import re
from typing import Dict, List, Optional

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_INDEX_CACHE: Dict[str, dict] = {}

_WORD = re.compile(r"[a-z][a-z0-9_]{2,}")
STOP = {"the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "will", "must", "shall",
        "should", "have", "has", "had", "not", "but", "into", "than", "then", "they", "them", "their",
        "there", "which", "when", "where", "what", "who", "how", "all", "any", "can", "may", "also",
        "only", "been", "being", "such", "each", "more", "most", "other", "some", "over", "under"}


def _tokenise(text: str) -> List[str]:
    return [w for w in _WORD.findall((text or "").lower()) if w not in STOP]


def _document_paths(root: Optional[str] = None) -> List[str]:
    root = root or ROOT
    paths: List[str] = []
    src = os.path.join(root, "sources")
    if os.path.isdir(src):
        paths += [os.path.join(src, f) for f in sorted(os.listdir(src)) if f.endswith(".md")]
    specs = os.path.join(root, "knowledge", "financial-system", "specifications")
    if os.path.isdir(specs):
        paths += [os.path.join(specs, f) for f in sorted(os.listdir(specs)) if f.endswith(".md")]
    return paths


def _chunk_document(path: str, rel: str) -> List[dict]:
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    chunks: List[dict] = []
    heading = "(document)"
    buf: List[str] = []

    def flush():
        if not buf:
            return
        body = re.sub(r"\s+", " ", " ".join(buf)).strip()
        buf.clear()
        if len(body) < 20:
            return
        # split long sections into sentence-bounded chunks
        pieces, current = [], ""
        for sent in re.split(r"(?<=[.!?])\s+", body):
            if len(current) + len(sent) + 1 > 800 and current:
                pieces.append(current)
                current = sent
            else:
                current = (current + " " + sent).strip()
        if current:
            pieces.append(current)
        for i, piece in enumerate(pieces):
            chunks.append({"doc": rel, "heading": heading, "chunk": i, "text": piece})

    for line in text.splitlines():
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            flush()
            heading = m.group(2).strip()
        else:
            if not line.strip():
                buf.append("")
            else:
                buf.append(line.strip())
    flush()
    return chunks


def build_index(root: Optional[str] = None) -> dict:
    root = root or ROOT
    if root in _INDEX_CACHE:
        return _INDEX_CACHE[root]
    chunks: List[dict] = []
    for p in _document_paths(root):
        rel = os.path.relpath(p, root)
        try:
            chunks.extend(_chunk_document(p, rel))
        except OSError:
            continue
    df: Dict[str, int] = {}
    for c in chunks:
        toks = set(_tokenise(c["text"]) + _tokenise(c["heading"]) + _tokenise(c["doc"]))
        c["tf"] = {}
        for t in _tokenise(c["text"]):
            c["tf"][t] = c["tf"].get(t, 0) + 1
        for t in toks:
            df[t] = df.get(t, 0) + 1
        c["len"] = max(1, sum(c["tf"].values()))
    index = {"chunks": chunks, "df": df, "n": len(chunks), "root": root}
    _INDEX_CACHE[root] = index
    return index


def search(query: str, limit: int = 5, root: Optional[str] = None) -> List[dict]:
    q = _tokenise(query)
    idx = build_index(root)
    if not q or not idx["chunks"]:
        return []
    n = max(1, idx["n"])
    scores = []
    for c in idx["chunks"]:
        score = 0.0
        for t in set(q):
            tf = c["tf"].get(t, 0)
            if not tf:
                continue
            idf = math.log(1.0 + n / (1.0 + idx["df"].get(t, 0)))
            score += (1.0 + math.log(tf)) * idf
        if score > 0:
            scores.append((score / math.sqrt(c["len"]), c))
    scores.sort(key=lambda x: (-x[0], x[1]["doc"], x[1]["chunk"]))
    out = []
    for score, c in scores[: max(1, min(int(limit), 20))]:
        out.append({"doc": c["doc"], "heading": c["heading"], "chunk": c["chunk"],
                    "score": round(score, 4), "text": c["text"][:900]})
    return out


def ask(question: str, limit: int = 5) -> dict:
    question = str(question or "").strip()
    if len(question) < 3:
        from ..store_audit import ApiError
        raise ApiError(422, "invalid_question", "question must be at least 3 characters")
    passages = search(question, limit=limit)
    idx = build_index()
    citations = sorted({f"{p['doc']} § {p['heading']}" for p in passages})
    summary = ("Retrieved " + str(len(passages)) + " passage(s) from the documents derived from the analysed "
               "AI chat feeds. This is extractive retrieval with citations; no generative model is used.") if passages else \
              "No matching passages were found in the analysed chat-feed documents."
    return {
        "question": question,
        "answer_summary": summary,
        "passages": passages,
        "citations": citations,
        "method": "tfidf-extractive",
        "model": "none (deterministic retrieval, stdlib only)",
        "documents_indexed": idx["n"],
        "corpus": "sources/*.md (handoff, conversation, specification, controls) + knowledge/financial-system/specifications/*.md",
        "honest_note": "This is not an LLM answer; it quotes the source documents so every claim is traceable.",
    }
