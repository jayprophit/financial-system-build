# Reconciling with existing repositories (`jayprophit` ecosystem)

The protocol says: *inspect what already exists before creating anything new; preserve existing
permanent identifiers; do not overwrite functioning implementations.*

This note records what was inspected before building this repository and how EKEA relates to it.

## Inspected before building (2026-12-29)

| Repository | Observed structure | Relevance |
| --- | --- | --- |
| `jayprophit/Genesis` | `registry/requirements/shard-0001.json` (`GEN-REQ-0045-01`…), `registry/CAPABILITY_REGISTRY.json`, `registry/SCOPE_REGISTER.json`, `registry/POL-SCOPE-0001.json`, `docs/AETHERIUS_ENGINEERING_DIRECTIVE_AND_DOCUMENT_TO_ARCHITECTURE_PROTOCOL_2026-12-23.md`, `genesis_model/capability_registry.py` | Existing requirement programme and registries; source of the legacy-ID convention |
| `jayprophit/Aetherius-OS`, `Aetherius_One`, `Agent-Bridge`, `agent-bridge-comm`, `hive-mind-rea-template`, `Materials-Atlas-Table-Codex---MAT` | Present as public repositories | Proposed consumers of a shared knowledge engine (protocol "Recommended application" table) |

## Decisions

1. **New repository rather than modifying Genesis.** The protocol is a cross-project engine; adding
   it to Genesis would couple unrelated repos. No existing repository was modified.
2. **Legacy IDs are preserved verbatim.** `reconcile.py` reads `{req_id, name, description,
   ladder_state, acceptance, dependencies}` records and stores `req_id` in `legacy_ids` on both the
   `BLK` and `REQ` records. `INF-…`, `GEN-REQ-…` or any other prefix are never renumbered.
3. **Existing states are not promoted.** A legacy `ladder_state` is stored as `legacy_status`; the
   canonical lifecycle becomes `MAPPED` (or `PROPOSED` for speculative content), because a registry
   row is a documented requirement, not implementation evidence.
4. **Dependencies are re-linked.** Legacy dependency IDs (e.g. `INF-0001`) become `DEPENDS_ON` edges
   between the new canonical records when both sides are present; unresolved ones are reported in
   the reconciliation stats as `unresolved_legacy_dependencies`.
5. **Duplicates merge, not overwrite.** If a legacy requirement matches an already extracted block,
   the legacy ID and source reference are appended to the canonical record and a `DUPLICATES` edge is
   recorded.
6. **Proposed project responsibilities** from the protocol's "Recommended application" table
   (Genesis = ingestion/coordination, Genesis Model = extraction/semantic analysis, Agent Bridge =
   communication, etc.) remain **proposals**. EKEA does not claim any of those repositories
   currently implement them. The deterministic extractor/classifier in this package is a working
   baseline that an embedding/LLM stage could later extend.

## Importing the Genesis requirement shard

The committed example (`examples/external-registry/legacy-inf-registry.json`) demonstrates the exact
format. To reconcile a real shard:

```bash
python3 -m ekae --root my-knowledge reconcile /path/to/shard-0001.json
```

Any JSON containing a `requirements` array (or a bare list of records) with `req_id`/`id` and
`description`/`statement`/`name` fields works.

## Items intentionally not performed here

- No automated scanning of the other 600+ repositories (mostly forks) — out of scope and unnecessary
  for a document-to-architecture engine.
- No modification, push or release to any other repository.
- No claims about the implementation status of any project named in the protocol.
