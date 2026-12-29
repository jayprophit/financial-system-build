"""Persistent engineering-knowledge store (protocol section 23).

Directory layout (created on demand, never destructive):

engineering-knowledge/
├── manifest.json
├── registries/            <registry>.json  + _id_ledger.json + _relationships.json
├── sources/raw/           preserved original files, named <SRC-id>__<filename>
├── ingestion/log.jsonl
├── extracted/items.jsonl
├── mappings/architecture.json
├── traceability/matrix.json + matrix.md
├── specifications/
├── work-packages/
├── reports/
├── checkpoints/
├── verification/
├── evidence/
├── gaps/ risks/ decisions/ learning/ research/ archive/ simulations/
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
from typing import Dict, Iterable, Iterator, List, Optional

from . import SCHEMA_VERSION, PROTOCOL_VERSION, __version__
from .ids import REGISTRIES, IdLedger

KNOWLEDGE_DIRS = [
    "sources/raw", "ingestion", "extracted", "registries", "architecture",
    "knowledge-graphs", "mappings", "traceability", "specifications", "research",
    "decisions", "work-packages", "implementation", "simulations", "verification",
    "evidence", "gaps", "risks", "failures", "learning", "reports", "checkpoints",
    "archive", "issues",
]


def now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()


def _write_json(path: str, obj) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=1, ensure_ascii=False, sort_keys=False)
        fh.write("\n")
    os.replace(tmp, path)


class Store:
    """File-backed JSON store. Every registry is a dict id -> record saved as
    registries/<registry>.json. Writes are atomic (temp file + rename)."""

    def __init__(self, root: str):
        self.root = os.path.abspath(root)
        self.manifest_path = os.path.join(self.root, "manifest.json")
        self.manifest: dict = {}
        self._cache: Dict[str, dict] = {}
        self._dirty: set = set()
        self.ledger = IdLedger()
        self.relationships: List[dict] = []
        if os.path.exists(self.manifest_path):
            self.load()
        else:
            self.init()

    # ------------------------------------------------------------------ init
    def init(self) -> None:
        for d in KNOWLEDGE_DIRS:
            os.makedirs(os.path.join(self.root, d), exist_ok=True)
        self.manifest = {
            "schema_version": SCHEMA_VERSION,
            "protocol_version": PROTOCOL_VERSION,
            "tool_version": __version__,
            "created_at": now_iso(),
            "updated_at": now_iso(),
            "run_counter": 0,
            "checkpoints": [],
        }
        self.ledger = IdLedger()
        self.relationships = []
        self._cache = {}
        self._dirty = set()
        self.save(force=True)

    def load(self) -> None:
        with open(self.manifest_path, encoding="utf-8") as fh:
            self.manifest = json.load(fh)
        for d in KNOWLEDGE_DIRS:
            os.makedirs(os.path.join(self.root, d), exist_ok=True)
        ledger_path = self.registry_path("_id_ledger")
        if os.path.exists(ledger_path):
            with open(ledger_path, encoding="utf-8") as fh:
                self.ledger = IdLedger.from_dict(json.load(fh))
        rel_path = self.registry_path("_relationships")
        if os.path.exists(rel_path):
            with open(rel_path, encoding="utf-8") as fh:
                self.relationships = json.load(fh)

    # ----------------------------------------------------------------- paths
    def path(self, *parts: str) -> str:
        return os.path.join(self.root, *parts)

    def registry_path(self, name: str) -> str:
        return os.path.join(self.root, "registries", f"{name}.json")

    # -------------------------------------------------------------- registry
    def registry(self, name: str) -> dict:
        if name not in self._cache:
            p = self.registry_path(name)
            if os.path.exists(p):
                with open(p, encoding="utf-8") as fh:
                    self._cache[name] = json.load(fh)
            else:
                self._cache[name] = {}
        return self._cache[name]

    def registry_for_prefix(self, prefix: str) -> dict:
        return self.registry(REGISTRIES[prefix][0])

    def put(self, prefix: str, record: dict) -> dict:
        name = REGISTRIES[prefix][0]
        reg = self.registry(name)
        reg[record["id"]] = record
        self._dirty.add(name)
        return record

    def get(self, ident: str) -> Optional[dict]:
        prefix = ident.split("-", 1)[0]
        if prefix not in REGISTRIES:
            return None
        return self.registry(REGISTRIES[prefix][0]).get(ident)

    def all_records(self) -> Iterator[dict]:
        for p in REGISTRIES:
            reg = self.registry(REGISTRIES[p][0])
            for rec in reg.values():
                yield rec

    def add_relationship(self, src: str, rel: str, dst: str, **extra) -> dict:
        for existing in self.relationships:
            if existing["src"] == src and existing["rel"] == rel and existing["dst"] == dst:
                existing.update({k: v for k, v in extra.items() if v is not None})
                return existing
        edge = {
            "id": f"REL-{len(self.relationships) + 1:06d}",
            "src": src, "rel": rel, "dst": dst,
            "evidence": extra.get("evidence", ""),
            "version": extra.get("version", "1.0"),
            "verification_status": extra.get("verification_status", "UNVERIFIED"),
            "created_at": now_iso(),
        }
        self.relationships.append(edge)
        self._dirty.add("_relationships")
        return edge

    # ------------------------------------------------------------------ files
    def read_raw(self, source_record: dict) -> bytes:
        p = self.path(source_record["archived_path"])
        with open(p, "rb") as fh:
            return fh.read()

    def log_ingestion(self, entry: dict) -> None:
        line = json.dumps(entry, ensure_ascii=False) + "\n"
        with open(self.path("ingestion", "log.jsonl"), "a", encoding="utf-8") as fh:
            fh.write(line)

    # ------------------------------------------------------------------ save
    def save(self, force: bool = False) -> None:
        if force or "_relationships" in self._dirty:
            _write_json(self.registry_path("_relationships"), self.relationships)
        for name in sorted(self._dirty):
            if name == "_relationships":
                continue
            _write_json(self.registry_path(name), self._cache[name])
        if force or self._dirty:
            _write_json(self.registry_path("_id_ledger"), self.ledger.to_dict())
        self._dirty.clear()
        self.manifest["updated_at"] = now_iso()
        _write_json(self.manifest_path, self.manifest)

    # ------------------------------------------------------------ checkpoints
    def checkpoint(self, label: str = "", extra: Optional[dict] = None) -> dict:
        self.manifest["run_counter"] = int(self.manifest.get("run_counter", 0)) + 1
        n = self.manifest["run_counter"]
        cp = {
            "checkpoint_id": f"CHK-{n:04d}",
            "created_at": now_iso(),
            "label": label,
            "counts": self.counts(),
        }
        if extra:
            cp["detail"] = extra
        self.save()
        _write_json(self.path("checkpoints", f"checkpoint-{n:04d}.json"), cp)
        self.manifest.setdefault("checkpoints", []).append(cp["checkpoint_id"])
        _write_json(self.manifest_path, self.manifest)
        return cp

    def counts(self) -> Dict[str, int]:
        out = {}
        for p in REGISTRIES:
            out[p] = len(self.registry(REGISTRIES[p][0]))
        out["REL"] = len(self.relationships)
        return out
