# Learning path (protocol §21)

Four levels of explanation for each concept: **Beginner** (what/why), **Intermediate** (how it
connects), **Advanced** (interfaces, dependencies), **Expert** (trade-offs, verification).

---

## 1. Source registry

- **Beginner** — Every document, spreadsheet, code file or note that you feed in gets a permanent
  name like `SRC-000003`, plus a fingerprint (checksum) and a saved copy. Nothing gets lost.
- **Intermediate** — The registry feeds extraction and traceability: every requirement later points
  back to the exact source, section and line range it came from.
- **Advanced** — Backed by `registries/sources.json`, atomic writes, an append-only ID ledger, and a
  byte-for-byte archived copy whose SHA-256 is re-checked by `verify`.
- **Expert** — Trade-off: storing originals doubles disk usage in exchange for reproducibility.
  Binary formats are catalogued with their limits instead of being silently dropped; best-effort
  parsers report `extraction_coverage: null` because a byte ratio would be misleading.

## 2. Atomic building block vs compound requirement

- **Beginner** — "The ledger must support encrypted sync with offline access, automatic conflict
  resolution and cloud storage" is really four separate jobs. EKEA splits it so each job can be
  assigned, built and tested on its own.
- **Intermediate** — Each atomic clause becomes its own `REQ-…` + `BLK-…`, while the derived clauses
  keep a pointer (`compound_parent_text`) and `DERIVED_FROM`/`CONTAINS` edges to the head clause.
- **Advanced** — Splitting is deterministic: find the modal verb (`must`, `shall`, `should`, `must
  not`…), split a `with <list>` tail on commas/`and`, split verb-phrase `and` chains and `;`
  clauses. Confidence is downgraded for non-normative modals.
- **Expert** — Over-splitting risks losing shared context (subject, encryption scope). EKEA stores
  the full original sentence on every clause so a reviewer can reconstruct it; a production system
  would add human review for splits that change meaning.

## 3. Evidence classes

- **Beginner** — A sentence saying "we should add this" is not proof that it exists or works. Labels
  like `PROPOSED_IMPLEMENTATION`, `USER_DEFINED_REQUIREMENT` and `EXISTING_IMPLEMENTATION` keep that
  honest.
- **Intermediate** — Reports use the label to decide what still needs building, testing and
  verifying.
- **Advanced** — `classify.py` assigns class + confidence + basis from kind, source type and modal
  verb. Code symbols become `EXISTING_IMPLEMENTATION` (existence only), never `VERIFIED`.
- **Expert** — The evidence ladder is: documented → requirement → implemented → integrated → tested →
  verified → independently verified → accepted. The verifier refuses a `VERIFIED` label without an
  evidence record, so the ladder cannot be climbed by editing a field.

## 4. Deduplication

- **Beginner** — The same requirement repeated in two documents is stored once, with both sources
  listed.
- **Intermediate** — Exact normalised matches and near-duplicates (Jaccard token similarity ≥ 0.88
  within the same block type) are merged into the canonical record; a `DUPLICATES` edge records the
  relationship.
- **Advanced** — The dedupe index (`registries/_dedupe.json`) persists across runs, so an
  incremental ingestion does not recreate blocks.
- **Expert** — Token-set similarity is cheap and explainable but misses paraphrases with different
  vocabulary; the protocol's "semantic duplicates" beyond that threshold need an embedding model,
  deliberately not required here.

## 5. Architecture layers and the graph

- **Beginner** — Each block is tagged with the parts of a system it belongs to, e.g. "Security and
  cryptography" or "User interfaces".
- **Intermediate** — Layers are `ARC-…` records; blocks link via `PART_OF`, so you can ask "what does
  the security layer contain?".
- **Advanced** — 40 regex-based layer patterns with boundary matching (so "cross-device" no longer
  triggers "device"/hardware); multi-layer by design; cycles are only checked for dependency-type
  edges to avoid false positives.
- **Expert** — Keyword layer mapping is a high-recall, medium-precision heuristic. It is auditable:
  `mappings/architecture.json` lists every block per layer and blocks can be re-mapped explicitly.

## 6. Supporting requirements (proposals)

- **Beginner** — From "support sync", EKEA suggests related things a real product needs (recovery,
  status display, identity). These are ideas for you to approve — clearly marked `PROPOSED`.
- **Intermediate** — They link with `PROPOSED_FROM` to the base requirement and appear in the matrix
  with lifecycle `PROPOSED`.
- **Advanced** — Rule table in `blocks.SUPPORT_RULES`; proposals are skipped if a duplicate already
  exists; acceptance criteria always carry `PROPOSED_UNREVIEWED`.
- **Expert** — Proposals expand scope, which the protocol forbids doing silently. They are excluded
  from the "source-defined requirements" denominator, so they cannot inflate coverage.

## 7. Specifications and work packages

- **Beginner** — For each requirement, the tool writes a spec listing what is known and,
  importantly, what is **not** known.
- **Intermediate** — `INCOMPLETE` specs list missing details (inputs, performance, tests…). Work
  packages turn a spec into a bounded job with sequence, tests, rollback and boundaries.
- **Advanced** — Acceptance criteria generated by the engine are never marked approved; work package
  authorisation explicitly forbids production deploys and paid spend.
- **Expert** — This separates *specification* (what should be true) from *verification* (evidence
  that it is true). The knowledge base tracks both without conflating them.

## 8. Honest metrics

- **Beginner** — "3 of 10 requirements have an implementation" is useful; a single "72% done" number
  is not.
- **Intermediate** — Each metric shows numerator, denominator, scope, method, and says `unknown`
  when the denominator is zero.
- **Advanced** — No combined overall percentage is computed anywhere (`report.py`).
- **Expert** — Coverage of *mapping* is cheap to reach 100%; implementation, testing and
  independent verification are the metrics that matter and start at 0% for a document-only build.
  That is the intended result.

---

## Practical exercises

1. Add a new finance requirement note with three `must` sentences and one `should` sentence. Run the pipeline and find the confidence difference between them in `registries/requirements.json`.
2. Write a compound finance requirement (e.g. "The ledger must support X with A, B and C") and verify it splits into four blocks; inspect `_relationships.json` for `DERIVED_FROM`/`CONTAINS`.
3. Add a second copy of `financial-system-specification.md` under another name. Confirm `DUPLICATES` edges appear and the
   block count does not increase.
4. Set a requirement's `lifecycle_status` to `VERIFIED` without evidence and run `python3 -m ekae verify` — read which check fails and why.
5. Create a failed/inaccessible source (e.g. rename a `.png`) and confirm it is catalogued as
   `INACCESSIBLE` with a limitation note.
6. Run `python3 -m ekae export` and inspect the SQL export's `records` and `relationships` tables.

## Glossary

| Term | Meaning |
| --- | --- |
| Building block | Atomic, traceable engineering unit (`BLK-…`) |
| Evidence class | How strongly a statement is supported |
| Lifecycle state | Controlled progress state of a record |
| Traceability matrix | Requirement → source → block → layer → impl → test → evidence |
| Gap | A missing link or missing engineering element (`GAP-…`) |
| VRF / EVD | Verification record / evidence record |
| WPK | Work package — bounded authorised implementation job |
