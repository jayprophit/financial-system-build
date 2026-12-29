# Protocol mapping — Universal Document-to-Architecture Engineering Protocol v1.0

This document maps every numbered section of the protocol to the implementation and states
honestly where an item is only partly supported or out of scope for an offline, stdlib-only tool.

| § | Protocol requirement | Implementation | Status |
| --- | --- | --- | --- |
| 1 | Multidisciplinary role; don't merely summarise | Pipeline turns sources into registered, mapped, testable blocks (`ekae/engine.py`) | Implemented |
| 2 | Universal source ingestion (documents, structured data, code, visual/multimedia) | `ekae/ingest.py`: md/txt/html/rst/log, json/jsonl, yaml/yml, toml, xml, csv/tsv, ini/cfg/conf/env/properties, sql, 16 code extensions, docx, xlsx, best-effort pdf; binaries catalogued | Implemented with documented limits; audio/video/Figma/CAD/dB are catalogued as binary and reported `INACCESSIBLE` (no media decoder in stdlib) |
| 2 | Inaccessible/unsupported recorded, never hidden | `processing_status` = `INACCESSIBLE`/`PARTIAL`, `known_limitations`, `parse_error`, `extraction_coverage` | Implemented |
| 2 | Untrusted content never executed; injection flagged | `architecture.detect_injection`, stored in `untrusted_instruction_flags`; no eval/exec/subprocess anywhere | Implemented (verified by test + VRF check) |
| 3 | Source registry with provenance fields & permanent IDs | `sources` registry: 30+ fields per record; never re-issued (append-only `_id_ledger.json`) | Implemented |
| 4 | Deep extraction with exact locators; compound splitting | `ekae/extract.py`: sections, line ranges, atomic clause decomposition, tables, dict/AST code symbols, test-plan rows, config keys | Implemented (deterministic heuristics) |
| 5 | Evidence classification + confidence + basis | `ekae/classify.py`: 16 evidence classes; `confidence`, `confidence_basis` | Implemented |
| 6 | Atomic building block fields | `blocks._block_record`: all protocol fields present; unknowns are `UNKNOWN`, never invented | Implemented |
| 7 | 50 registries with ID prefixes | `ekae/ids.py` `REGISTRIES` (all 50 prefixes) | Implemented; records are created only where the pipeline has real data |
| 8 | Hierarchical decomposition | `hierarchy_level`, `hierarchy_rank`; `PART_OF` edges to blocks/sources/layers | Implemented |
| 9 | 40 architecture layers, multi-layer | `ekae/architecture.py` `LAYERS` (regex-based, boundary-safe), `ARC-…` layer entities | Implemented; taxonomy extensible |
| 10 | Typed relationship graph, evidence/version/verification per edge | `store.add_relationship`; 32 relationship types; cycle/dangling/orphan analysis in `ekae/graph.py` | Implemented |
| 11 | Bidirectional traceability + 11 finding reports | `ekae/trace.py` `build_matrix`, `findings`, `write_matrix` | Implemented |
| 12 | Repository reconciliation | `ekae/reconcile.py`: imports legacy registries, reserves IDs, links legacy dependencies | Implemented for structured registries; arbitrary git history scanning is not performed by this package (source files can be ingested directly) |
| 13 | Deduplication & conflict handling | exact + Jaccard ≥ 0.88 semantic dedupe within a block type, `DUPLICATES` edges, provenance merged into canonical record | Implemented |
| 14 | Gap analysis | 11 gap categories registered as `GAP-…`, stable across re-runs, each linked to affected items | Implemented |
| 15 | External research | Not automatic (tool is offline and needs no network). `RES-…`, `EXP-…` registries exist for manual registration | Out of scope by design; documented |
| 16 | Engineering specification | `ekae/spec.py` `generate_spec`, completeness = `INCOMPLETE` with explicit missing details | Implemented |
| 17 | Work packages | `generate_work_package`; authorisation boundaries forbid paid spend and production deploys | Implemented |
| 18 | Implementation and integration | Engine does not modify downstream code; it generates work packages and tracks implementation references; source code symbols become `FNC`/`CMP` blocks with `EXISTING_IMPLEMENTATION` | Implemented as authoring/planning support; execution is left to authorised agents/humans |
| 19 | Testing, simulation, verification | Test-plan CSV rows register `TST-…` with `executed: false`; the only tests the engine runs are its own 58 unit/integration tests and the VRF integrity checks | Implemented for knowledge-base verification; downstream test execution is not claimed |
| 20 | Lifecycle states, separate stages | `LIFECYCLE_STATES` + `AUX_STATES`; separate metrics per stage | Implemented |
| 21 | Educational accessibility | `docs/LEARNING_PATH.md` with four levels of explanation per concept; glossary; exercises | Implemented (documentation) |
| 22 | Machine-readable records & exports | JSON, JSONL, YAML, CSV, SQL, DOT, Mermaid; schemas in `schemas/` | Implemented |
| 23 | Persistent knowledge directory | `ekae/store.py` `KNOWLEDGE_DIRS`; all protocol directories created even if empty | Implemented |
| 24 | Honest coverage reporting | `ekae/report.py`: numerator/denominator/scope/method; `percent = null` when denominator is 0; no combined score | Implemented |
| 25 | Continuous execution loop | `ekae/engine.py` runs the supported phases in order and checkpoints each run in `checkpoints/` and `reports/run-CHK-*.json` | Implemented |
| 26 | Incremental updates | Unchanged files (same checksum + origin) are not reprocessed; changed files get new `SRC` IDs; re-runs are idempotent (tested) | Implemented; old versions are preserved, not deleted |
| 27 | Definition of done | `docs/ARCHITECTURE.md` "Definition of done" checklist mapped to stored fields | Implemented as data model + verifier checks; completion is never auto-declared |
| 28 | Begin by inspecting existing environment | `ekae/reconcile.py` and `docs/EXISTING_PROJECT_RECONCILIATION.md` | Implemented for registries; see doc |

## What "PASS" means in the verification report

`python3 -m ekae verify` runs 9 checks *about the knowledge base itself*:

1. `id_format_and_uniqueness`
2. `registry_bidirectional_links` (REQ ↔ BLK)
3. `referential_integrity` (no dangling edge)
4. `lifecycle_state_validity`
5. `no_completion_claims_without_evidence`
6. `provenance_resolvable` (every block's source exists)
7. `archived_source_integrity` (SHA-256 of archived copies)
8. `dedupe_index_integrity`
9. `untrusted_content_contained`

A PASS is recorded as a `VRF-…` record with an `EVD-…` evidence record containing the environment,
timestamp and every check detail. It is **not** an acceptance test of any product built from the
requirements.
