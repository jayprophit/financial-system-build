# Changelog

## 1.0.0 — 2026-12-29

First complete implementation of the Universal Document-to-Architecture Engineering Protocol v1.0.

- 50 universal registries with append-only permanent IDs (`SRC`, `BLK`, `REQ`, `GAP`, `VRF`, `WPK`, `EVD`, …)
- Ingestion with checksums, archived originals, injection flagging and honest `PARTIAL` / `INACCESSIBLE`
  status for DOCX, XLSX, best-effort PDF and binary files
- Deterministic deep extraction: modal-verb requirements, compound decomposition, tables, risks,
  constraints, assumptions, questions, decisions, code symbols (Python `ast` + generic), config keys,
  test-plan rows
- Building blocks with every protocol §6 field and typed registry records
- Exact + semantic dedupe with provenance preservation
- Existing-registry reconciliation preserving `INF-…` / `GEN-REQ-…` legacy IDs and dependencies
- 40-layer boundary-safe architecture mapping, hierarchy levels and category classification
- Relationship graph (32 edge types) with cycle, dangling and orphan analysis
- Traceability matrix, 11 finding reports, stable `GAP-…` registration
- Specification and work-package generation with `INCOMPLETE` honesty and proposed-only criteria
- 9-check integrity verifier producing `VRF-…` and `EVD-…` records
- Honest coverage metrics (numerator/denominator/scope/method; `unknown` when denominator is zero)
- Exports: JSON, JSONL, YAML, CSV, SQL, DOT, Mermaid
- CLI (`init`, `ingest`, `run`, `status`, `report`, `verify`, `export`, `query`, `search`, `spec`,
  `work-package`, `reconcile`, `decide`)
- 59 unit/integration tests; CI workflow; example showcase excerpt
