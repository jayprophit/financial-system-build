# Reconciliation with the existing Genesis programme

The source material for this repository comes from the owner's own Genesis project:

| Source | Location | Use here |
| --- | --- | --- |
| `docs/GENESIS_FINANCIAL_INTELLIGENCE_HANDOFF.md` (Genesis repo) | copied to `sources/financial-intelligence-handoff.md` | Derived working-state handoff for the "Financial AI System Build" conversation |
| `docs/GENESIS_FINANCIAL_INTELLIGENCE_CONVERSATION_2026-04-25.md` (Genesis repo) | copied to `sources/financial-ai-system-build-conversation.md` | Absorbed conversation, including the compiled 50-section handoff |
| `FIN-0001 … FIN-0005` requirement identifiers | `registries/legacy-financial-requirements.json` | Legacy identifiers preserved verbatim during reconciliation |

## Decisions

1. **The financial system description is the requirement authority for this repository.** The master
   engineering protocol (Universal Document-to-Architecture Protocol v1.0) is used as the method that
   turns that description into registered requirements, specifications and work packages.
2. **Legacy identifiers are never renumbered.** `reconcile.py` keeps `FIN-…` in `legacy_ids` on both
   `BLK` and `REQ` records, preserves the legacy `ladder_state` as `legacy_status`, and re-links legacy
   `dependencies` as `DEPENDS_ON` edges (`FIN-0002 → FIN-0001`, `FIN-0003 → FIN-0002`,
   `FIN-0004 → FIN-0003`, `FIN-0005 → FIN-0002`).
3. **A legacy registry row is a documented requirement, not implementation evidence.** Canonical
   lifecycle starts at `MAPPED` (never `VERIFIED`). It advances to `IMPLEMENTED` only where an
   `implementation_refs` symbol is found in ingested code, which then creates an `IMPLEMENTS` edge
   from the real code block (`EXISTING_IMPLEMENTATION`).
4. **Duplicates merge, nothing is overwritten.** If a specification sentence and a legacy requirement
   describe the same thing, the legacy id is appended to the canonical record and a `DUPLICATES` edge
   is recorded.
5. **The Genesis repository itself was not modified.** Genesis remains the wider ecosystem; this
   repository is the standalone financial-system build requested by the owner, with its own working
   slice and knowledge base.
6. **Revalidate time-sensitive facts.** Fees, APYs, platform availability and regulations in the
   conversation are treated as historical notes (see `sources/financial-system-specification.md` §3),
   not facts.

## Importing another registry

```bash
python3 -m ekae --root knowledge-store reconcile path/to/registry.json
```

Any JSON containing a `requirements` array (or a bare list) with `req_id`/`id` and
`description`/`statement`/`name` fields works; optional `implementation_refs`, `dependencies`,
`ladder_state` and `acceptance` are understood.
