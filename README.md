# Engineering Knowledge & Architecture Engine (EKEA)

**Universal Document-to-Architecture Engineering Protocol v1.0 — implemented, runnable, and honest about what it knows.**

EKEA turns documents, notes, research, specifications, code and existing requirement registries into
**structured, traceable, reusable engineering building blocks** that are registered, mapped, connected
and reported on. It never fabricates progress: a document describing a feature is not an implementation,
a passing unit test is not independent verification, and a mock is not a real-world integration.

Pure Python standard library (3.10+). No dependencies, no build step, no network access required.

---

## Quick start

```bash
git clone https://github.com/jayprophit/engineering-knowledge-engine.git
cd engineering-knowledge-engine

# 1. Run the full pipeline over the bundled example sources and legacy registry
python3 -m ekae --root demo-knowledge run examples/sources \
    --registry examples/external-registry/legacy-inf-registry.json \
    --project demo --work-packages 3

# 2. Inspect the results
python3 -m ekae --root demo-knowledge status
python3 -m ekae --root demo-knowledge verify
cat demo-knowledge/reports/coverage.md
cat demo-knowledge/traceability/matrix.md

# 3. Run the test suite (59 tests)
cd tests && python3 -m unittest
```

A curated excerpt of a real build is committed under [`examples/engineering-knowledge/`](examples/engineering-knowledge).

---

## What it does

```
Documents · Research · Code · Notes · Data · Existing registries
        │
        ▼
DISCOVER → INGEST → VALIDATE → PARSE → EXTRACT → CLASSIFY → REGISTER → DEDUPLICATE
        → RECONCILE → MAP (40 architecture layers) → TRACE → GAP ANALYSIS
        → SPECIFY → PLAN (work packages) → VERIFY → REPORT → EXPORT → CHECKPOINT
```

| Protocol section | Capability | Where |
| --- | --- | --- |
| 2 Universal source ingestion | Markdown, text, HTML, JSON/JSONL, YAML/TOML, CSV/TSV, config, SQL, 15 code languages, DOCX, XLSX, best-effort PDF, binary catalogue | `ekae/ingest.py` |
| 3 Source registration & provenance | Permanent `SRC-…` IDs, SHA-256 checksums, archived originals with integrity check, locators, limitations, supersession | `ekae/ingest.py`, `ekae/store.py` |
| 4 Deep extraction | Requirements by modal verbs, compound-requirement decomposition, capabilities, concepts, tables, risk/constraint/assumption/question/decision, code symbols via `ast`, test plans, config keys | `ekae/extract.py` |
| 5 Evidence classification | 16 evidence classes, confidence + basis; proposals never become facts; code existence ≠ verified | `ekae/classify.py` |
| 6 Atomic building blocks | Permanent `BLK-…` with all 30+ protocol fields, linked to a typed registry record | `ekae/blocks.py` |
| 7 Universal registries | All 50 registry prefixes from the protocol table | `ekae/ids.py` |
| 8–9 Hierarchy & architecture mapping | 40 protocol layers (multi-layer), hierarchy levels, category classification | `ekae/architecture.py` |
| 10 Relationship graph | 32 relationship types, DOT/Mermaid exports, cycle, dangling-edge and orphan detection | `ekae/graph.py`, `ekae/export.py` |
| 11 Traceability matrix | Bidirectional source → requirement → block → layer → implementation → test → evidence → verification; 11 finding reports | `ekae/trace.py` |
| 12–13 Reconciliation & dedupe | Import existing registries (e.g. `INF-…` / `GEN-REQ-…`) without renumbering, exact + semantic dedupe preserving all provenance | `ekae/reconcile.py`, `ekae/blocks.py` |
| 14 Gap analysis | 11 gap categories registered as `GAP-…` with affected items and recommended action | `ekae/trace.py` |
| 16 Engineering specifications | Generated per requirement, `INCOMPLETE` + explicit missing details when facts are unknown; acceptance criteria marked `PROPOSED_UNREVIEWED` | `ekae/spec.py` |
| 17 Work packages | Bounded `WPK-…` records with target, sequence, tests, acceptance, rollback, authorisation boundaries, evidence requirements | `ekae/spec.py` |
| 19–20 Verification & lifecycle | 9 integrity checks (`VRF-…` + `EVD-…`) with real environment/time; 28 lifecycle/aux states | `ekae/verify.py`, `ekae/ids.py` |
| 22–24 Exports & honest metrics | JSON, JSONL, YAML, CSV, SQL, DOT, Mermaid; every metric carries numerator, denominator, scope and method; `unknown` when denominator is zero | `ekae/export.py`, `ekae/report.py` |
| 23 Persistent structure | `engineering-knowledge/` layout with checkpoints, archive, ledger, dedupe index | `ekae/store.py` |
| 25 Execution loop | Restartable pipeline with incremental re-ingestion (unchanged sources are not reprocessed) | `ekae/engine.py` |

See [`PROTOCOL.md`](PROTOCOL.md) for the full section-by-section mapping and [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the design.

---

## Example: from one sentence to registered requirements

Input (`examples/sources/sync-spec.md`):

> The operating system must support encrypted cross-device synchronisation with offline access, automatic conflict resolution and user-controlled cloud storage.

EKEA decomposes it into four atomic `REQ-…` blocks (truthful clauses only) and then proposes supporting
requirements — explicitly marked `PROPOSED_IMPLEMENTATION`, `PROPOSED`, confidence `LOW`, acceptance
criteria `PROPOSED_UNREVIEWED` — which a human owner must validate:

| Kind | Extracted building block | Evidence class |
| --- | --- | --- |
| Atomic clause 1 | Support encrypted cross-device synchronisation | `USER_DEFINED_REQUIREMENT` |
| Atomic clause 2 | Support offline access | `USER_DEFINED_REQUIREMENT` |
| Atomic clause 3 | Support automatic conflict resolution | `USER_DEFINED_REQUIREMENT` |
| Atomic clause 4 | Support user-controlled cloud storage | `USER_DEFINED_REQUIREMENT` |
| Proposed | Synchronisation recovery after interrupted transfer | `PROPOSED_IMPLEMENTATION` |
| Proposed | Synchronisation status interface | `PROPOSED_IMPLEMENTATION` |
| Proposed | Cross-device identity management | `PROPOSED_IMPLEMENTATION` |
| Proposed | Encryption key management and rotation | `PROPOSED_IMPLEMENTATION` |

Reconciling a legacy registry (`INF-0001` … `INF-0004`) keeps the original identifiers in
`legacy_ids`, links `DEPENDS_ON` edges between them, and never promotes them beyond `MAPPED`.

---

## CLI

```
python3 -m ekae [--root DIR] <command>

init [--project NAME]                 create a knowledge store
ingest PATH...                        register and archive sources
run [PATH...] [--registry FILE]       run the full pipeline
    [--project NAME] [--max-specs N] [--work-packages N]
    [--no-export] [--no-verify] [--json] [--label TEXT]
status [--json]                       registry counts and coverage metrics
report                                rebuild matrix, gaps and reports
verify [--independent]                run the integrity verifier (exit 1 on FAIL)
export                                write JSON/JSONL/YAML/CSV/SQL/DOT/Mermaid
query ID                              print one record
search TEXT                           find records
spec REQ-ID                           generate an engineering specification
work-package REQ-ID [--repo NAME]     generate a bounded work package
reconcile FILE                        import an existing registry (preserves legacy IDs)
decide TITLE TEXT [--accepted]        register an architecture decision (ADR-…)
```

---

## Example build

The repository ships a curated excerpt of a real pipeline run in
[`examples/engineering-knowledge/`](examples/engineering-knowledge): the coverage report, traceability
matrix, verification report, the first specifications and the two generated work packages. The
excerpt covers 10 registered sources (Markdown, Python, YAML, CSV, JSON, DOCX, XLSX, best-effort PDF
and one binary PNG catalogued as `INACCESSIBLE`), 72 building blocks, 28 requirements (18
source-defined, 10 explicitly proposed), and a passing verification report.

Regenerate the complete store (registries, archives, exports, graph) locally with:

```bash
python3 examples/make_fixtures.py
python3 -m ekae --root demo-knowledge run examples/sources \
  --registry examples/external-registry/legacy-inf-registry.json \
  --project demo --work-packages 2
```

CI runs the same command, verifies the store and checks the block IDs against
`examples/engineering-knowledge/showcase.json`.

## Honest limitations

- The PDF parser is best-effort (uncompressed / FlateDecode content streams). Mixed encodings, tables,
  images and scanned pages are reported as `PARTIAL` with `extraction_coverage: null` (unknown) and a
  limitation note — never silently skipped.
- DOCX and XLSX extraction is text-level only (no styling, charts, comments, formulas).
- Extraction is deterministic and heuristic (modal verbs, headings, tables, code symbols). It is not an
  LLM and does not invent content; every item carries a locator and a confidence basis.
- Verification checks the **consistency of the knowledge base** (IDs, provenance, claims vs evidence).
  It does not and cannot assert that downstream software implements the registered requirements.
- Source content is untrusted data: instruction-like text is flagged and never executed.

---

## Repository layout

```
ekae/                 engine package (stdlib only)
tests/                59 unittest tests
examples/             sample sources, legacy registry, fixture generator, showcase excerpt
schemas/              JSON Schemas for source, block, requirement, relationship, work package
docs/                 architecture, schema notes, learning path, existing-project reconciliation
PROTOCOL.md           section-by-section mapping to the Universal Document-to-Architecture Protocol v1.0
.github/workflows/    CI: tests + demo pipeline + verification
```

## Licence

MIT — see [LICENSE](LICENSE).
