# Changelog

## 2.0.0 — 2026-12-29

Re-scoped and rebuilt the repository as the **Financial System Build** (Genesis Financial
Intelligence System), renamed to `jayprophit/financial-system-build`.

### Added
- **Full-stack financial system slice** (`financial_system/`, stdlib + SQLite):
  - multi-currency double-entry ledger with idempotent references, immutable entries, linked reversals, trial balance
  - deterministic risk engine (order notional, position, open-order, daily-loss, reserve, emergency stop)
  - policy engine (AI proposes only, AI cannot change limits or self-promote, research cannot trade, live gates)
  - paper trading with deterministic simulated fills, fees, ledger settlement and positions; live orders honestly refused (`live_not_connected`)
  - promotion gates (research → backtest → walk-forward → out-of-sample → paper → risk validation → approved), live enablement with confirmation phrase, emergency stop, terms versioning
  - portfolio valuation, simulated market data & FX adapters, yield projections, DCA backtest
  - PBKDF2 passwords, hashed bearer tokens, RBAC (viewer/trader/admin), rate limits, hash-chained audit trail
  - versioned REST API (`/api/v1`) and a browser dashboard
  - 37 full-stack tests over a real HTTP server
- **Finance requirement corpus** in `sources/`: Genesis financial handoff and conversation (provenance), derived financial-system specification, accounting policy, risk limits, engine config, test plan, DOCX/XLSX/PDF/PNG fixtures.
- **Legacy `FIN-0001 … FIN-0005` registry** with implementation references linked to real code blocks (`IMPLEMENTS` edges) during reconciliation.
- **Curated knowledge build** in `knowledge/financial-system/` (coverage, traceability matrix, verification PASS, specs, work packages, `showcase.json`).

### Changed
- Repository renamed from `engineering-knowledge-engine` to `financial-system-build`.
- Knowledge pipeline now ingests the finance corpus plus `financial_system/` code; curated showcase replaces the previous notes-product example.
- `reconcile.py` links `implementation_refs` to `EXISTING_IMPLEMENTATION` code blocks and marks implementation coverage honestly.
- Metrics fixes: specification coverage counts only source-defined requirements; incoming `IMPLEMENTS` edges count toward implementation coverage; dedupe returns the canonical block id.

## 1.0.0 — 2026-12-29

First complete implementation of the Universal Document-to-Architecture Engineering Protocol v1.0
(see `PROTOCOL.md`): 50 registries, ingestion with provenance, extraction, evidence classification,
atomic building blocks, 40-layer architecture mapping, relationship graph, traceability, gap
analysis, specifications, work packages, verification, honest coverage metrics, exports and CLI.
