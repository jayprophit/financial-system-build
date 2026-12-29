# Architecture

## Module map

| Module | Responsibility |
| --- | --- |
| `ekae/ids.py` | Registry table (50 prefixes), lifecycle states, evidence classes, relationship types, append-only `IdLedger` |
| `ekae/store.py` | File-backed JSON store, atomic writes, directory layout, relationships, checkpoints |
| `ekae/ingest.py` | Discovery, checksums, archive, format parsers, injection flagging |
| `ekae/extract.py` | Deep extraction with locators and compound-requirement decomposition |
| `ekae/classify.py` | Evidence class, confidence and basis |
| `ekae/architecture.py` | 40-layer taxonomy (regex), category classifier, hierarchy levels, injection patterns |
| `ekae/blocks.py` | Building blocks, typed registry records, dedupe, supporting-requirement proposals |
| `ekae/reconcile.py` | Import of existing registries with legacy ID preservation |
| `ekae/graph.py` | Relationship graph analysis |
| `ekae/trace.py` | Traceability matrix, findings, gap registration |
| `ekae/spec.py` | Specifications and work packages |
| `ekae/report.py` | Coverage metrics and markdown/JSON reports |
| `ekae/export.py` | JSON/JSONL/YAML/CSV/SQL/DOT/Mermaid exporters |
| `ekae/verify.py` | Integrity verification records (`VRF`/`EVD`) |
| `ekae/engine.py` | Pipeline orchestration and restartability |
| `ekae/cli.py` | Command-line interface |

## Data flow

```
file bytes ──► SRC (checksum, archive) ──► parsed text
                                   │
                                   ▼
                     candidate items (with locators)
                                   │
              classify ──► dedupe ──► BLK + typed record (REQ/CAP/FNC/CMP/…)
                                   │
                relationships: DERIVED_FROM, PART_OF, DOCUMENTED_BY,
                               DESCRIBED_BY, PROPOSED_FROM, DUPLICATES
                                   │
        traceability row ◄── trace ──► findings ──► GAP records
                                   │
                 SPEC (markdown) ──► WPK (json) ──► VRF + EVD ──► exports
```

## Invariants enforced by tests and the verifier

- Every registry record has a valid, unique permanent ID; IDs are never reused after restart.
- Every requirement has exactly one building block and vice versa (`registry_record`).
- Every block resolves to at least one registered source and an architecture layer.
- No record may hold `TESTED`/`VERIFIED`/`ACCEPTED` lifecycle without an evidence record.
- Proposals (`PROPOSED_IMPLEMENTATION`) never carry approved acceptance criteria.
- Dependencies, layers and lineage only reference existing IDs.
- Archived source bytes always match the registered SHA-256.

## Definition of done (protocol §27) — where each condition lives

| Condition | Field / record |
| --- | --- |
| Source registered, provenance preserved | `BLK.source_refs[]`, `SRC.*` |
| Purpose understood, ID assigned | `BLK.purpose`, `BLK.id` |
| Requirements specified | `REQ.statement`, `_specs[REQ]` |
| Architectural position mapped | `BLK.architecture_layers`, `PART_OF → ARC` |
| Dependencies resolved | `BLK.dependencies`, `DEPENDS_ON` edges |
| Interfaces defined | `BLK.interfaces`, `INT-…` records |
| Implementation exists | `REQ.implementation_refs`, `IMPLEMENTS`/`SATISFIES` edges, `lifecycle_status ≥ IMPLEMENTED` |
| Integrations function | `lifecycle_status ≥ INTEGRATED` + evidence |
| Configurations documented | `CFG-…`, `BLK.configuration` |
| Security satisfied | `BLK.security_requirements`, `SEC-…` |
| Acceptance approved and met | `acceptance_criteria[].status == APPROVED`, `acceptance_status == ACCEPTED` |
| Tests executed successfully | `TST.executed == true`, `TST.result == PASS`, linked `TESTED_BY` |
| Evidence recorded | `EVD-…` record linked `EVIDENCED_BY` |
| Independent verification | `VRF-…` with `independent: true`, `VERIFIED_BY` |
| Documentation current | `BLK.version_history`, spec files |
| Lifecycle reflects reality | `lifecycle_status`; checked by `verify` |

The engine never sets the later states itself. Advancing a record to `TESTED`, `VERIFIED` or
`ACCEPTED` is a human/authorised-agent decision that must attach evidence first — otherwise the
verifier fails the knowledge base.

## Adding a new source language or parser

1. Add the extension → kind mapping in `ingest.TEXT_EXT` / `SPECIAL_EXT`.
2. Implement `parse_<fmt>(data) -> (text, kind, meta)` and dispatch in `parse_source_bytes`.
3. Mark coverage honestly: `PARTIAL` with `extraction_coverage = None` for best-effort parsers.
4. Add a fixture to `examples/make_fixtures.py` and a test in `tests/test_pipeline.py`.

## Extending the architecture taxonomy

Edit `ekae/architecture.py::LAYERS` using boundary-safe regex patterns, then update the 40-layer
breadth test in `tests/test_extraction.py` if the layer count changes intentionally.
