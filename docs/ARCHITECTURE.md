# Architecture — Financial System Build

Two cooperating parts share one repository and one requirement vocabulary (`FIN-…` legacy IDs → `REQ-…` canonical records):

1. **`financial_system/`** — the running financial platform slice.
2. **`ekae/`** — the document-to-architecture engine that turns the finance requirement corpus into traceable building blocks, specifications and work packages.

```
sources/ (handoff, conversation, specification, policy, risk table, config, fixtures)
registries/legacy-financial-requirements.json  (FIN-0001 … FIN-0005)
        │
        ▼  ekae pipeline (ingest → extract → classify → register → map → trace → specify → verify)
knowledge/financial-system/  (reports, matrix, specs, work packages, showcase.json)
        │  IMPLEMENTS links (only when the referenced symbol exists in financial_system/)
        ▼
financial_system/  (ledger · risk · policy · trading · portfolio · yield · system · api · dashboard)
```

## Financial system components

```
                ┌──────────────────────────── Browser dashboard (static/index.html) ───────────────────────────┐
                │  portfolio · risk · accounts · trial balance · journal form · order ticket · governance · audit │
                └───────────────────────────────────────────┬───────────────────────────────────────────────────┘
                                                            │ JSON over HTTP, Bearer token
                                          ┌─────────────────▼─────────────────┐
                                          │  api.py  /api/v1  (validation,     │
                                          │  auth, roles, rate limits, CSP)    │
                                          └───┬───────────┬────────────┬───────┘
                                              │           │            │
                    ┌─────────────────────────▼──┐  ┌─────▼──────┐  ┌──▼───────────────┐
                    │ auth.py  sessions & roles  │  │ service.py │  │ portfolio.py      │
                    │ store_audit.py hash chain  │  │ mode/gates │  │ valuation, P&L    │
                    └───────────────┬────────────┘  │ emergency  │  └──────────────▲───┘
                                    │               └─────┬──────┘                 │
                                    │                     │                        │
                                    │        ┌────────────▼─────────────┐          │
                                    │        │ trading.py order pipeline │          │
                                    │        │ proposed → risk → policy  │──────────┘
                                    │        │ → accepted → filled       │
                                    │        └───┬───────────────┬──────┘
                                    │            │               │
                       ┌────────────▼───┐  ┌─────▼──────┐  ┌─────▼──────────────┐
                       │ risk.py        │  │ policy.py  │  │ ledger.py          │
                       │ deterministic  │  │ AI proposes│  │ double-entry,      │
                       │ limits & stop  │  │ only gates │  │ idempotent, immutable│
                       └────────┬───────┘  └────────────┘  └─────────┬──────────┘
                                │                                     │
                                └───────────────┬─────────────────────┘
                                                ▼
                        SQLite (WAL) — users, sessions, accounts, journal_entries,
                        postings, instruments, fx_rates, orders, risk_limits,
                        positions, system_state, promotion_gates, audit_log
                                                ▲
                        marketdata.py: SimulatedMarketData (paper/backtest) ·
                                       NullExchangeAdapter (live = not connected)
                        yieldcalc.py: compound projections + DCA backtest (simulated)
```

### Order lifecycle (enforced server-side)

```
POST /api/v1/orders
  ├─ validate payload, instrument, qty, type, mode, proposed_by
  ├─ idempotency by client_order_id → existing order returned
  ├─ insert order status=proposed
  ├─ RiskEngine.evaluate_order        (deterministic; audit risk.evaluation)
  │     emergency stop · max order notional · symbol position limit ·
  │     max open orders · max daily loss · cash · min reserve
  │     fail → status=risk_rejected  (order retained with reason)
  ├─ PolicyEngine.evaluate_order
  │     viewer forbidden · research cannot trade · AI live needs approval_ref ·
  │     live requires live_enabled + all promotion gates complete
  │     fail → status=policy_rejected
  ├─ mode=live → NullExchangeAdapter → rejected (live_not_connected)   [no fake fills]
  └─ mode=paper → accepted → deterministic fill (market, or marketable limit)
        ├─ ledger postings: inventory/fees/cash (buy) or cash/fees/inventory/realised P&L (sell)
        ├─ positions update (qty, average cost)
        └─ status=filled, filled_price_minor, fee_minor, audit order.filled
```

### Ledger invariants

- ≥ 2 postings; positive integer minor-unit amounts; accounts must exist.
- Debits == credits **per currency** (multi-currency safe).
- `ref` is an idempotency key: identical payload returns the original entry; different payload → `409 reference_conflict`.
- Entries are never edited or deleted: corrections use `reverse_entry`, which creates a linked mirror entry and marks the original `reversed`; double reversal is rejected.
- Every write is wrapped in `BEGIN IMMEDIATE … COMMIT` with rollback on error.

### Risk limits (seeded, admin-changeable only)

| Scope | Key | Default | Meaning |
| --- | --- | --- | --- |
| global | max_order_notional_minor | 50,000 | max single order notional |
| global | max_daily_loss_minor | 20,000 | max realised loss per day |
| global | min_reserve_minor | 900 | cash that must remain unspent |
| global | max_open_orders | 20 | simultaneous open orders |
| symbol | BTC / ETH / SPY / VWRL / GB00B24XFJ94 | 100k / 75k / 150k / 150k / 200k | max position notional per instrument |

Limit changes are admin-only, refuse `proposed_by: "ai"`, and are audited with `previous` and `new`.

### Audit chain

`audit_log.hash = sha256(prev_hash | ts | actor | action | canonical_json(detail))`, genesis `prev_hash = "GENESIS"`. `GET /api/v1/audit/verify` replays the chain and reports the first bad id. Tested by tampering with a row and confirming detection.

## Knowledge engine (`ekae/`) mapping

The engine is unchanged in design from the Universal Document-to-Architecture Protocol v1.0 (see `PROTOCOL.md`):

- `ingest.py` — discover, hash, archive, parse (md/txt/html/json/yaml/csv/sql/code/docx/xlsx/pdf/binary).
- `extract.py` — modal-verb requirements, compound decomposition, tables, risks/constraints/assumptions/questions/decisions, AST symbols, test-plan rows, config keys.
- `classify.py` — 16 evidence classes with confidence and basis.
- `blocks.py` — atomic `BLK-…` + typed records, exact + semantic dedupe, proposed supporting requirements (never approved).
- `architecture.py` — 40 boundary-safe architecture layers and categories.
- `reconcile.py` — imports `FIN-…` registries preserving IDs, states and dependencies; links `implementation_refs` to `EXISTING_IMPLEMENTATION` code blocks with `IMPLEMENTS` edges only when the symbol exists.
- `graph.py`, `trace.py`, `spec.py`, `report.py`, `export.py`, `verify.py`, `engine.py`, `cli.py`.

## Definition of done (what "built" means here)

| Item | Status in this build |
| --- | --- |
| Financial domain specification extracted and registered | Done — 127 requirements, 532 building blocks, traceability matrix |
| Ledger, risk (incl. drawdown circuit breaker + concentration + protections), policy, trading, portfolio, system, reconciliation, strategy, alerts, reports, backup services implemented | Done, with 68 full-stack tests |
| TOTP MFA, exchange-adapter contract (Null default + Simulated sandbox), online backup/restore | Done |
| AI Intelligence engine (features, regime, reproducible models, backtests, proposals with human approval, retrieval over analysed chat-feed documents) | Done — see `docs/AI_SYSTEM.md` |
| Ops surface | Migrations runner, readiness/metrics endpoints, OpenAPI 3.1, Dockerfile/compose, security headers, structured request logs |
| REST API + dashboard | Done, tested over real HTTP |
| Legacy `FIN` identifiers preserved and linked to code | Done (5/5 linked; implementation coverage honestly 4.3%) |
| Live exchange integration | **Not done by design** — gated and refused (`live_not_connected`) |
| Independent verification of every requirement | **Not claimed** — coverage reports 0/117 |
| Regulatory/compliance sign-off | **Not done** — open questions recorded |
