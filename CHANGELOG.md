# Changelog

## 5.5.0 — 2026-12-30

- Federation handoff published: `agent-bridge-comm` issue #70 (`engineering-bridge`, `eb-report`) — message `FH-001-2026-12-30`, cycle FH-001, protocol 1.2.0. Acknowledgement pending (no `eb-review`/`eb-ack` yet); docs/AGENT_BRIDGE_HANDOFF.md updated with published status.

## 5.4.1 — 2026-12-30

- Added `tests_app/test_ecosystem_package.py` (package contract + export determinism) and a CI drift check (`scripts/export_ecosystem_package.py` must match the committed package).

## 5.4.0 — 2026-12-30

- Ecosystem integration: `docs/ECOSYSTEM_INTEGRATION.md` (mapping to Ergynth, passive-incomes, 3d-blockchain, Aetherius One/OS, Agent Bridge + agent-bridge-comm, MAT, AI supply chain, Hive Mind builds), `scripts/export_ecosystem_package.py` + `ecosystem/financial-system-build.package.json` (`ecosystem.knowledge-package/v1`), `docs/AGENT_BRIDGE_HANDOFF.md` draft message (not auto-posted).

## 5.3.4 — 2026-12-30

- Added `tests_app/test_seed_demo.py` (seed-demo creates demo strategy/rule/notification/snapshot and is idempotent across re-runs).

## 5.3.3 — 2026-12-30

- Added `docs/STATUS.md`: consolidated project status (capabilities by area, verified numbers, environment-blocked items, safety posture).

## 5.3.2 — 2026-12-30

- README: documented /metrics, /ws, backup and demo-tour snippets; exact edge count (5,899).

## 5.3.1 — 2026-12-30

- Added `scripts/demo_tour.py` (guided 11-step walkthrough over the in-process API: login, journal, paper order, AI proposal with human approval, snapshot, performance, CGT, alert rule, PDF tear sheet, audit verification) and a CI step running it.

## 5.3.0 — 2026-12-30

- `seed-demo` now seeds a demo strategy (`btc-dca-demo`), alert rule, equity snapshot and notification (idempotent, simulated) so every dashboard tab has content immediately.
- CI smoke-checks `/metrics`; USER_GUIDE documents v5.1/v5.2 UI additions; knowledge rebuilt (1016 blocks, verification PASS).

## 5.2.0 — 2026-12-30

UI + contract sync for the blocker-removal pass.

### Added
- Dashboard exposes v5.1 capabilities: Ledger **Reports & exports** (CGT report, PDF tear-sheet download, text-ledger download), Risk **Anomaly check**, AI **Walk-forward + sentiment**, AI **Option chain + Monte-Carlo FIRE**, Analytics **Portfolio optimiser (4 methods)**, **Yield curve bootstrapper**, **Provider switch + vault key storage**.
- OpenAPI 3.1 expanded to 136 paths covering every v5.1 endpoint (/orders/{id} PUT, /ledger pending/chain/query/text/import, /ledger-rules, /reports/cgt, /reports/tearsheet.pdf, notifications, webhooks, vault, providers, DeFi, FIX/ISO 20022, optimisers, curve, option chain, FIRE MC, walk-forward, market-making, sentiment, anomaly, live-adapter, /ws, /metrics).
- Knowledge rebuilt: 1015 building blocks, 5,894 edges, verification PASS.

## 5.1.0 — 2026-12-30

Blocker-removal pass: 29 of 30 backlog items implemented or made configurable; 4 environment-blocked items documented honestly.

### Added
- Migration `007_blockers`: trailing-stop columns, journal entries with pending/void/expiry/tags/chain, `ledger_rules`, `webhooks`, `webhook_outbox`, `notifications`, `provider_keys`.
- Trading: `trailing_stop` orders (ratcheting extreme), `PUT /api/v1/orders/{id}` cancel/replace with risk re-check.
- Ledger: two-phase pending entries (`pending`, `/commit`, `/void`, `/ledger/pending/expire`, excluded from balances/trial), atomic `/ledger/chains`, `/ledger/query`, plain-text `/ledger/export.txt` + `/ledger/import-text`, ledger rules engine (auto-tagging), CSV/OFX/QIF statement import.
- Reports: UK-style CGT (same-day → 30-day B&B → Section 104 pool), stdlib PDF tear sheet, Prometheus `/metrics`, CSV exports.
- Notifications + signed webhooks (HMAC-SHA256 outbox + dispatch), SMTP and Telegram channel adapters, in-app notifications.
- Providers: market-provider switch (`simulated` | `binance_public` via public endpoints), signed `BinanceSpotAdapter` (tested against a local stub; live routing gated by policy), provider key vault with rotation (`FIN_MASTER_KEY`), read-only Ethereum JSON-RPC DeFi balances.
- Messaging: FIX 4.4 NewOrderSingle/ExecutionReport builders with checksum + parser; ISO 20022 pain.001 export.
- Analytics: optimisers (`inverse_vol`, `min_variance`, `max_sharpe`, `hrp`), yield-curve bootstrap + bond pricing, option chain + binomial American pricer, seeded Monte-Carlo FIRE, lexicon sentiment, anomaly scoring, walk-forward optimiser, toy market-making backtest.
- WebSocket `/ws` server + event bus; Kubernetes manifests (`deploy/k8s/`) and PostgreSQL schema exporter (`deploy/postgres/`).
- 24 new tests (144 financial-system tests); knowledge base rebuilt with `sources/blocker-resolution.md`.
- Remaining environment-blocked: PostgreSQL runtime driver, OCR, real-venue live certification, in-process multi-tenancy/HSM-WORM (documented, not claimed).

## 5.0.0 — 2026-12-30

Competitive benchmark pass and benchmark-driven enhancements.

### Added
- `benchmarks/`: `README.md` (method + evidence limits), `COMPETITIVE_BENCHMARK.md` (OSS, closed products, standards, patents, fiction/theory/games → mechanisms), `feature-matrix.md` (14 README keyword scan vs this build), `backlog.json` (30 honest backlog items), `research/` (fetched GitHub metadata, 14 READMEs, 35 Wikipedia extracts, Google Patents results).
- `sources/benchmark-synthesis.md` ingested into the knowledge base (872 blocks, 191 requirements).
- Migration `006_benchmark` (orders rebuild with stop/stop_limit + TIF/expiry/trigger columns; `alert_rules`).
- `financial_system/analytics.py` + endpoints: order book, bond analytics, Black-Scholes options + IV, risk analytics (correlation, portfolio VaR/CVaR, Kelly, ruin), stress tests + scenarios, FIRE projection, screener, alert rules CRUD + evaluation, dividend ledger posting, CSV export (`/api/v1/reports/export`).
- Advanced orders: `stop`, `stop_limit`, `time_in_force` gtc/day/ioc/fok, `stop_price_minor`, DAY expiry, `POST /api/v1/orders/evaluate-triggers`; risk preview at stop price.
- Dashboard: new **Analytics** tab (order book, bond, option, risk, stress, FIRE, screener, alert rules, dividend, CSV export); Trading ticket gains stop/stop-limit, TIF and trigger evaluation.
- 19 new tests (120 financial-system tests; 179 total); OpenAPI updated; README/USER_GUIDE/RUNBOOK updated.

## 4.1.0 — 2026-12-29

Proper executive dashboard.

### Added
- Migration `005_dashboard` (`equity_snapshots`), automatic snapshot on every fill, `POST /api/v1/portfolio/snapshot`, `GET /api/v1/portfolio/snapshots`, and `GET /api/v1/reports/performance` (TWR, annualised volatility, Sharpe, max drawdown, series; CAGR only with ≥ 1 day of history).
- Rebuilt dashboard view: hero bar (greeting · auto-refresh 10/30/60s · last-updated · ＋ Snapshot · ■ Emergency stop), six KPI tiles with sparkline and delta chip, equity curve with range selector + performance meta (falls back to simulated BTC market), allocation donut, drawdown gauge + limit-utilisation bars, AI insight card (regime chips, VaR, P(up) bar, Propose trade), persistent watchlist with per-symbol sparklines, market movers (1d/7d/30d), open positions, alerts feed, merged order + audit activity feed, service health.
- Canvas chart helpers (`drawLine`, `drawSpark`, `drawRiskGauge`, `drawEquityChart`) with HiDPI and theme-aware colours.
- 6 new tests (101 financial-system tests; 160 total); docs/USER_GUIDE.md dashboard section.

## 4.0.0 — 2026-12-29

Rich 2026/2027 interface system for the financial AI platform.

### Added
- Redesigned dependency-free dashboard (`static/index.html`, `styles.css`, `app.js`) with glass surfaces, animated aurora ambience, bento layout, sticky glass top bar and sidebar shell (mobile slide-in drawer under 900 px).
- Themes: dark / light / auto (follows `prefers-color-scheme`) plus five accent palettes (Aurora, Cyan, Emerald, Amber, Magenta), persisted; `prefers-color-scheme` CSS fallback.
- Canvas charts: simulated market line chart (90 daily candles, HiDPI, redrawn on resize/theme) and allocation donut with centre total and legend.
- UX: ⌘K/Ctrl+K command palette, toast notifications, slide-over detail drawer for JSON, drawdown meter, skeleton/shimmer styles, focus-visible rings, `prefers-reduced-motion`, accessible labels.
- Dashboard quick actions and `data-goto` cross-view jumps; "ℹ" proposal drawer; AI analysis summary chips.
- 6 new UI tests (95 financial-system tests; 154 total) and knowledge base rebuilt with the UI files ingested (773 blocks, 4,574 edges, PASS).

## 3.0.0 — 2026-12-29

Financial AI system built from the documents derived from the analysed AI chat feeds.

### Added
- `financial_system/ai/` package (stdlib only, deterministic, offline):
  - deterministic features with no look-ahead; rule-based regime + anomaly classification with reasons
  - reproducible logistic direction model, experiment log, champion/challenger registry, admin-only promotion (first model per name bootstraps as champion)
  - realistic backtester (`momentum`, `mean_reversion`, `dca`, `buy_hold`) with fees/spread/slippage, next-day execution lag, chronological out-of-sample split, bias-guard list and full metrics
  - historical VaR95/VaR99/CVaR95 forecast; FIFO P&L attribution; inverse-volatility allocation proposal capped by risk limits
  - extractive TF-IDF retrieval with citations over the analysed chat-feed documents and generated specs ("ask" + deterministic research notes); explicitly not an LLM
  - AI proposals with rationale, regime, confidence, citations, deterministic risk preview and policy preview; **human approval required**; execution routed through the existing risk and policy gates as `proposed_by="ai"`; live proposals need an admin and remain refused while no live adapter is connected
- `sources/ai-intelligence-blueprint.md` — AI subsystem blueprint traced to handoff requirements 4–9, 20, 22, 25, 26, 32.
- Migration `004_ai` (`ai_models`, `ai_experiments`, `ai_proposals`, `ai_backtests`).
- `/api/v1/ai/*` endpoints + OpenAPI 3.1 entries; **AI tab** in the dashboard (analysis, proposals with approve/reject/execute, model training & promotion, backtests, document Q&A, optimiser, attribution).
- `docs/AI_SYSTEM.md`; 21 new tests (89 financial-system tests; 148 total); knowledge base rebuilt including the blueprint and AI code.

## 2.2.0 — 2026-12-29

Finishing pass — the remaining financial-system controls and operations.

### Added
- TOTP MFA (RFC 6238) per account: `/api/v1/auth/mfa` (status), `/enroll`, `/activate`, `/disable`; login accepts `totp_code` when enabled. Migration `003_risk_mfa`.
- Drawdown **circuit breaker**: peak equity tracked, breach of `max_drawdown_pct` trips it (buys refused, critical alert, audit), admin-only audited reset `/api/v1/risk/circuit-breaker/reset`.
- Asset-class **concentration limit** (`max_asset_class_pct`) enforced by the risk engine.
- Position **protections**: `PUT /api/v1/positions/{symbol}/protection` (stop-loss / take-profit) and `POST /api/v1/risk/protections/evaluate` placing deterministic paper sells on breach.
- Provider-neutral `ExchangeAdapter` contract (11 methods) with `NullExchangeAdapter` (default; refuses live) and `SimulatedExchangeAdapter` (offline sandbox for contract tests, clearly labelled simulated).
- Online **backup/restore** CLI with integrity check and SHA-256 (`financial_system backup|restore`).
- Dashboard additions: drawdown/breaker panel, protections card, breaker reset, MFA enrollment panel.
- Docs: `docs/SECURITY.md`, `docs/RUNBOOK.md`, `docs/USER_GUIDE.md`; OpenAPI updated.
- Fixed disposal accounting so realised P&L excludes fees (fees expensed to 5000) and realised-today is derived from ledger postings.
- 12 new tests (68 financial-system tests; 127 total).

## 2.1.0 — 2026-12-29

Full-stack completion of the Financial System Build.

### Added
- Versioned migrations (`schema_migrations`, `002_fullstack.sql`) with idempotent runner.
- Admin user management API (list/create/role/disable) with self-protection and session revocation.
- Broker-statement reconciliation service + persisted runs (`/api/v1/reconciliation`).
- Strategy registry (dca/rebalance/grid/manual) with per-strategy promotion stages and simulated backtest runs (`/api/v1/strategies`, `/api/v1/backtests`).
- Risk/policy/emergency alerts with acknowledgement workflow (`/api/v1/alerts`).
- Balance-sheet report (`/api/v1/reports/balance-sheet`) checking assets = liabilities + equity + retained earnings per currency.
- Observability: `/api/v1/metrics`, `/api/v1/ready`, `/api/v1/meta`, structured request logs.
- OpenAPI 3.1 document (`financial_system/openapi.json`, served at `/api/v1/openapi.json`).
- Tabbed web dashboard split into `index.html`, `styles.css`, `app.js` covering Dashboard, Ledger + reconciliation, Trading, Risk & Alerts, Strategies, Governance, Simulator, Audit and Admin, served with a strict Content-Security-Policy.
- Dockerfile (non-root, healthcheck), docker-compose.yml, .env.example, `scripts/run_dev.sh`, `docs/DEPLOYMENT.md` with a hardening checklist.
- 19 new full-stack tests (56 total for the financial system; 115 with the engine suite).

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
