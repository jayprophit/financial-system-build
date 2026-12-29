"""Universal source ingestion (protocol sections 2 and 3).

Discovers every file, computes a checksum, preserves the original bytes, parses
supported formats with standard-library parsers, and records honestly what
could not be parsed. Source content is treated as UNTRUSTED DATA: nothing in a
source is ever executed; instruction-like text is only flagged.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
import zipfile
import zlib
from html.parser import HTMLParser
from typing import Dict, List, Optional, Tuple

from .architecture import detect_injection
from .store import Store, now_iso, sha256_bytes

IGNORED_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "engineering-knowledge", ".mypy_cache", ".pytest_cache"}
SKIP_EXT = {".pyc", ".pyo", ".o", ".so", ".dylib", ".dll", ".class", ".jar", ".wasm", ".bin", ".exe", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".mp3", ".mp4", ".mov", ".zip", ".gz", ".tar", ".7z"}

TEXT_EXT = {
    ".md": "markdown", ".markdown": "markdown", ".txt": "text", ".rst": "text", ".log": "log",
    ".json": "json", ".jsonl": "jsonl", ".yaml": "yaml", ".yml": "yaml", ".toml": "toml",
    ".xml": "xml", ".csv": "csv", ".tsv": "tsv", ".html": "html", ".htm": "html",
    ".ini": "config", ".cfg": "config", ".conf": "config", ".env": "config", ".properties": "config",
    ".sql": "sql", ".py": "code", ".js": "code", ".ts": "code", ".tsx": "code", ".jsx": "code",
    ".java": "code", ".c": "code", ".h": "code", ".cpp": "code", ".hpp": "code", ".cs": "code",
    ".go": "code", ".rs": "code", ".rb": "code", ".php": "code", ".swift": "code", ".kt": "code",
    ".sh": "code", ".bash": "code", ".css": "code", ".scss": "code", ".lua": "code",
}
SPECIAL_EXT = {".docx": "docx", ".xlsx": "xlsx", ".pdf": "pdf"}

DOC_CLASS = {
    "markdown": "DOC", "text": "DOC", "log": "DAT", "json": "DAT", "jsonl": "DAT",
    "yaml": "DAT", "toml": "CFG", "xml": "DAT", "csv": "DAT", "tsv": "DAT",
    "html": "DOC", "config": "CFG", "sql": "DAT", "code": "DOC", "docx": "DOC",
    "xlsx": "DAT", "pdf": "DOC",
}


class _HTMLText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: List[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.parts.append("\n\n" + "#" * int(tag[1]) + " ")
        elif tag in ("p", "div", "li", "tr", "br", "section", "article"):
            self.parts.append("\n" + ("- " if tag == "li" else ""))

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def _strip_xml(xml_bytes: bytes, para_tags=("w:p", "a:p")) -> str:
    text = xml_bytes.decode("utf-8", "replace")
    for tag in para_tags:
        text = re.sub(rf"</{tag}>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&apos;", "'")
    return re.sub(r"\n{3,}", "\n\n", text)


def parse_docx(data: bytes) -> Tuple[str, str, dict]:
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
        parts = []
        for name in ("word/document.xml",):
            if name in zf.namelist():
                parts.append(_strip_xml(zf.read(name)))
        for name in sorted(zf.namelist()):
            if name.startswith("word/header") or name.startswith("word/footer"):
                parts.append(_strip_xml(zf.read(name)))
        text = "\n".join(p for p in parts if p.strip())
        return text, "docx", {"parser": "stdlib-zip-xml", "limitations": "Images, charts, comments and tracked changes are not extracted."}
    except Exception as exc:  # noqa: BLE001 - recorded honestly
        return "", "docx", {"parser": "stdlib-zip-xml", "error": str(exc), "limitations": "docx parse failed"}


def parse_xlsx(data: bytes) -> Tuple[str, str, dict]:
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
        shared: List[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            sx = zf.read("xl/sharedStrings.xml").decode("utf-8", "replace")
            shared = [re.sub(r"<[^>]+>", "", si) for si in re.findall(r"<si>(.*?)</si>", sx, flags=re.S)]
        out_lines = []
        sheets = [n for n in zf.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n)]
        for sheet in sorted(sheets):
            sx = zf.read(sheet).decode("utf-8", "replace")
            out_lines.append(f"## {sheet}")
            for row in re.findall(r"<row[^>]*>(.*?)</row>", sx, flags=re.S):
                cells = []
                for attrs, body in re.findall(r"<c([^>]*)>(.*?)</c>", row, flags=re.S):
                    val = re.search(r"<v>(.*?)</v>", body, flags=re.S)
                    if not val:
                        continue
                    v = val.group(1)
                    if 't="s"' in attrs:
                        try:
                            v = shared[int(v)]
                        except (ValueError, IndexError):
                            pass
                    cells.append(v)
                if cells:
                    out_lines.append("\t".join(cells))
        return "\n".join(out_lines), "xlsx", {"parser": "stdlib-zip-xml", "limitations": "Formulas, formatting, charts and merged-cell styling are not extracted."}
    except Exception as exc:  # noqa: BLE001
        return "", "xlsx", {"parser": "stdlib-zip-xml", "error": str(exc), "limitations": "xlsx parse failed"}


def parse_pdf(data: bytes) -> Tuple[str, str, dict]:
    """Best-effort text extraction from uncompressed/FlateDecode content
    streams. Never claims complete coverage; scanned/image PDFs are reported as
    inaccessible rather than silently ignored."""
    chunks: List[str] = []
    try:
        for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", data, flags=re.S):
            raw = m.group(1)
            doc = raw
            if raw[:2] in (b"\x78\x9c", b"\x78\xda", b"\x78\x01"):
                try:
                    doc = zlib.decompress(raw)
                except zlib.error:
                    continue
            if b"BT" not in doc and b"Tj" not in doc and b"TJ" not in doc:
                continue
            for tm in re.finditer(rb"\(((?:\\.|[^\\()])*)\)\s*Tj|\[((?:[^\[\]]|\\.)*)\]\s*TJ", doc):
                if tm.group(1) is not None:
                    chunks.append(_unescape_pdf(tm.group(1)))
                else:
                    for sm in re.finditer(rb"\(((?:\\.|[^\\()])*)\)", tm.group(2)):
                        chunks.append(_unescape_pdf(sm.group(1)))
    except Exception as exc:  # noqa: BLE001
        return "", "pdf", {"parser": "stdlib-zlib-best-effort", "error": str(exc), "limitations": "PDF text extraction failed."}
    text = " ".join(c for c in chunks if c).strip()
    limitations = "Best-effort content-stream extraction only; encodings (CID fonts), tables, images and scanned pages are not decoded. Treat as PARTIAL."
    return text, "pdf", {"parser": "stdlib-zlib-best-effort", "limitations": limitations}


def _unescape_pdf(b: bytes) -> str:
    s = b.decode("latin-1", "replace")
    s = s.replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\")
    s = re.sub(r"\\[nrtbf]", " ", s)
    return s


def parse_csv_text(text: str, delimiter: str = ",") -> str:
    rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    return "\n".join(" | ".join(c.strip() for c in r) for r in rows if any(c.strip() for c in r))


def parse_source_bytes(data: bytes, kind: str) -> Tuple[str, str, dict]:
    """Return (extracted_text, effective_kind, meta)."""
    if kind in ("docx", "xlsx", "pdf"):
        fn = {"docx": parse_docx, "xlsx": parse_xlsx, "pdf": parse_pdf}[kind]
        text, k, meta = fn(data)
        return text, k, meta
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("latin-1", "replace")
    if kind == "html":
        p = _HTMLText()
        p.feed(text)
        text = re.sub(r"\n{3,}", "\n\n", "".join(p.parts))
        return text, "html", {"parser": "stdlib-html.parser", "limitations": "Scripts/styles dropped; images and layout not extracted."}
    if kind == "csv":
        return parse_csv_text(text, ","), "csv", {"parser": "stdlib-csv", "limitations": "Rendered as pipe-separated rows."}
    if kind == "tsv":
        return parse_csv_text(text, "\t"), "tsv", {"parser": "stdlib-csv", "limitations": "Rendered as pipe-separated rows."}
    if kind == "jsonl":
        lines = []
        for i, line in enumerate(text.splitlines(), 1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                lines.append(json.dumps(obj, ensure_ascii=False, indent=1))
            except json.JSONDecodeError:
                lines.append(line)
        return "\n".join(lines), "jsonl", {"parser": "stdlib-json", "limitations": ""}
    return text, kind, {"parser": "text", "limitations": ""}


def kind_of(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    if ext in TEXT_EXT:
        return TEXT_EXT[ext]
    if ext in SPECIAL_EXT:
        return SPECIAL_EXT[ext]
    return "binary"


def discover(root: str) -> List[str]:
    root = os.path.abspath(root)
    out: List[str] = []
    if os.path.isfile(root):
        return [root]
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORED_DIRS and not d.startswith(".git"))
        for fn in sorted(filenames):
            if fn.startswith(".") and fn not in (".env",):
                continue
            out.append(os.path.join(dirpath, fn))
    return out


def ingest_file(store: Store, path: str, project: str = "", origin_root: str = "") -> dict:
    """Ingest one file. Returns the SRC record (new or already-known)."""
    path = os.path.abspath(path)
    with open(path, "rb") as fh:
        data = fh.read()
    digest = sha256_bytes(data)
    filename = os.path.basename(path)
    kind = kind_of(path)
    origin = os.path.relpath(path, origin_root) if origin_root and path.startswith(os.path.abspath(origin_root)) else filename

    # ---- incremental: do not re-process unchanged material (section 26)
    sources = store.registry("sources")
    for rec in sources.values():
        if rec.get("checksum") == digest and rec.get("origin", "").endswith(origin):
            rec.setdefault("runs", []).append(now_iso())
            rec["_already_ingested"] = True
            return rec

    # Every ingested file is catalogued in the Source Registry with a permanent
    # SRC id, whatever its format. Nothing is hidden, nothing is renumbered.
    prefix = "SRC"
    ident = store.ledger.allocate(prefix, f"ingest {origin}")

    archived_rel = os.path.join("sources", "raw", f"{ident}__{re.sub(r'[^A-Za-z0-9._-]', '_', filename)}")
    archived_abs = store.path(archived_rel)
    os.makedirs(os.path.dirname(archived_abs), exist_ok=True)
    with open(archived_abs, "wb") as fh:
        fh.write(data)
    # integrity copy
    with open(archived_abs, "rb") as fh:
        if sha256_bytes(fh.read()) != digest:
            raise IOError("archived copy checksum mismatch")

    meta: dict = {}
    text = ""
    status = "INGESTED"
    coverage = 1.0
    if kind == "binary":
        status = "INACCESSIBLE"
        meta = {"error": "unsupported binary format", "limitations": "Unsupported binary format; catalogued with checksum only, content not parsed."}
        coverage = 0.0
    else:
        text, kind, meta = parse_source_bytes(data, kind)
        if kind in ("pdf", "docx", "xlsx") and text.strip():
            status = "PARTIAL"
            # coverage measured as extracted printable chars vs file bytes is
            # misleading; we report coverage as UNKNOWN for best-effort parsers
            coverage = None
        if not text.strip():
            status = "INACCESSIBLE" if meta.get("error") else "PARTIAL"
            coverage = 0.0

    extraction_path = store.path("extracted", f"{ident}.txt")
    if text:
        with open(extraction_path, "w", encoding="utf-8") as fh:
            fh.write(text)

    injection = detect_injection(text) if text else []
    rec = {
        "id": ident,
        "registry": "sources",
        "permanent_id": ident,
        "name": filename,
        "original_filename": filename,
        "source_type": kind,
        "original_location": path,
        "origin": origin,
        "repository": project,
        "branch": "",
        "commit_hash": "",
        "file_path": origin,
        "author": "",
        "creation_date": "",
        "modification_date": _mtime_iso(path),
        "version": "1",
        "content_checksum": f"sha256:{digest}",
        "checksum": digest,
        "size_bytes": len(data),
        "licence": "UNKNOWN",
        "ownership": "UNKNOWN",
        "access_permissions": "read",
        "classification": "INTERNAL" if project else "UNCLASSIFIED",
        "trust_level": "UNTRUSTED_CONTENT",
        "processing_status": status,
        "lifecycle_status": status,
        "related_sources": [],
        "extraction_coverage": coverage,
        "extracted_characters": len(text),
        "known_limitations": meta.get("limitations", ""),
        "parser": meta.get("parser", "text"),
        "parse_error": meta.get("error", ""),
        "untrusted_instruction_flags": injection,
        "supersession_history": [],
        "archived_path": archived_rel,
        "extraction_path": os.path.relpath(extraction_path, store.root) if text else "",
        "ingested_at": now_iso(),
        "runs": [now_iso()],
        "content_ref": {"section": "whole file", "lines": "1-", "revision": "1"},
    }

    # duplicate content under another filename -> link, keep both records
    for other in sources.values():
        if other.get("checksum") == digest:
            rec["related_sources"].append(other["id"])
            rec["duplicate_of"] = other["id"]
            other.setdefault("related_sources", []).append(ident)
            store.add_relationship(ident, "DUPLICATES", other["id"], evidence="identical sha256")

    store.put(prefix, rec)
    store.log_ingestion({"ts": now_iso(), "source_id": ident, "path": path, "status": status,
                         "checksum": digest, "characters": len(text), "flags": injection})
    return rec


def _mtime_iso(path: str) -> str:
    import datetime as dt
    try:
        return dt.datetime.fromtimestamp(os.path.getmtime(path), dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except OSError:
        return ""


def ingest_path(store: Store, path: str, project: str = "") -> List[dict]:
    root = path if os.path.isdir(path) else os.path.dirname(path)
    records = []
    for f in discover(path):
        rec = ingest_file(store, f, project=project, origin_root=root)
        records.append(rec)
    store.save()
    return records
