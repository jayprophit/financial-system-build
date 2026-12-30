# Financial System Build

**Genesis Financial Intelligence System — a working full-stack financial platform with an AI Intelligence layer, built from the documents derived from the analysed AI chat feeds.**

This repository is the build of the financial system described in the Genesis "Financial AI System Build" conversation: a unified financial operating layer covering cash, fiat/FX, crypto, stocks/ETFs, bonds and gilts, commodities, staking, yield and DeFi — with cooperating engines (Capital, Portfolio, Trading, Yield, Risk, AI Intelligence, Execution, Learning/Simulation) behind one non-negotiable rule:

> **AI proposes only. A deterministic risk engine and policy engine gate every action. Research → Paper → Live. LIVE is disabled by default.**

Everything here is **pure Python standard library** (SQLite + `http.server`), runs offline, and is honest about its limits: market data is simulated, no live exchange is connected, and nothing promises a return.

---

## What is in this repo

| Layer | What it does | Where |
| --- | --- | --- |
| **Data sources** | The requirement corpus: the Genesis financial-intelligence handoff and conversation, a derived financial-system specification, accounting controls, risk-limit table, engine config, test plan, DOCX/XLSX/PDF/PNG fixtures | `sources/` |
| **Legacy requirements** | Existing `FIN-0001 … FIN-0005` identifiers (double-entry ledger, deterministic risk gate, AI-proposes-only policy, promotion gate, emergency stop) reconciled without renumbering, with implementation references | `registries/legacy-financial-requirements.json` |
| **Knowledge engine** | The Universal Document-to-Architecture Protocol pipeline: ingestion with provenance, extraction, evidence classification, atomic building blocks, 50 registries, 40-layer mapping, relationship graph, traceability matrix, gap analysis, specs, work packages, verification, exports | `ekae/` |
| **Curated knowledge build** | Output of the pipeline over the finance corpus, AI blueprint, benchmark synthesis and code: coverage report, traceability matrix, verification report, specifications, work packages, 1016 building blocks, 217 requirements | `knowledge/financial-system/` |
| **Financial system app** | The working slice: multi-currency double-entry ledger, deterministic risk engine, policy engine, paper trading with simulated fills, portfolio valuation, FX, yield projection, DCA backtest, hash-chained audit trail, versioned REST API, web dashboard | `financial_system/` |
| **AI Intelligence layer** | Deterministic stdlib AI system built from `sources/ai-intelligence-blueprint.md` (derived from the analysed chat feeds): features, regime/anomaly detection, reproducible logistic model with champion/challenger registry, realistic backtester with bias guards, VaR/CVaR forecast, FIFO attribution, inverse-vol allocation proposal, extractive document retrieval with citations, **AI proposals that require human approval and pass the risk & policy gates** | `financial_system/ai/`, dashboard **AI** tab |
| **Tests** | 59 knowledge-engine tests + 144 full-stack financial-system tests (real HTTP server, SQLite, migrations, ledger invariants, risk/policy gates, circuit breaker, protections, MFA, governance, reconciliation, strategies/backtests, admin/RBAC, alerts, audit tamper detection, adapters contract, backup/restore, AI engine, equity snapshots + performance, dashboard widgets, rich UI, advanced orders/TIF, bond/option/risk analytics, stress, FIRE, screener, alert rules, exports) | `tests/`, `tests_app/` |

---

## Quick start

### 1. Run the financial system

```bash
# create schema, demo users and an opening balance (simulated data)
python3 -m financial_system seed-demo --db data/financial.db

# start the API + dashboard on http://127.0.0.1:8080
python3 -m financial_system serve --db data/financial.db --port 8080
```

Guided walkthrough of the whole stack (no server needed): `python3 scripts/demo_tour.py`

Docker: `docker compose up --build` (see `Dockerfile`, `docker-compose.yml`, `docs/DEPLOYMENT.md`).

Open `http://127.0.0.1:8080` and sign in with one of the seeded demo accounts:

| Account | Role | Password |
| --- | --- | --- |
| `admin@example.test` | admin | `admin-pass-123` |
| `trader@example.test` | trader | `trader-pass-123` |
| `viewer@example.test` | viewer | `viewer-pass-123` |

Or create your own administrator: `python3 -m financial_system init-admin --email you@example.com --password 'a-strong-password'`.

Useful operations:

```bash
python3 -m financial_system backup  --db data/financial.db --out backups/financial.db   # online backup + integrity check
python3 -m financial_system restore --db data/restored.db  --input backups/financial.db
```

MFA: `POST /api/v1/auth/mfa/enroll` → add the secret to an authenticator app → `POST /api/v1/auth/mfa/activate {"totp_code": "..."}`; login then requires `totp_code`.

### 2. Run the tests

```bash
# knowledge engine — 59 tests
cd tests && python3 -m unittest

# financial system — 144 full-stack tests (HTTP server, SQLite, ledger, risk/policy gates,
# circuit breaker, protections, MFA, reconciliation, strategies, admin, backup/restore, AI engine,
# dashboard, UI, advanced orders/TIF, analytics (bonds/options/risk/stress/FIRE/screener), rules)
cd tests_app && python3 -m unittest
```

### 3. Rebuild the knowledge base from the sources

```bash
python3 scripts/build_financial_knowledge.py --out knowledge-store \
    --showcase knowledge/financial-system
python3 -m ekae --root knowledge-store verify
python3 -m ekae --root knowledge-store status
```

---

## The financial system slice

### Engines and services

| Module | Responsibility | Protocol links |
| --- | --- | --- |
| `financial_system/ledger.py` | Double-entry, multi-currency ledger: balanced postings per currency, idempotent references, immutable entries, single linked reversals, trial balance | `FIN-0001` |
| `financial_system/risk.py` | **Deterministic** risk engine: max order notional, per-symbol position limits, max open orders, max daily loss, minimum reserve, insufficient cash, emergency-stop block; admin-only audited limit changes | `FIN-0002` |
| `financial_system/policy.py` | Policy engine: AI proposes only (AI live orders need a human approval reference), AI cannot change live risk limits, RESEARCH cannot place orders, LIVE requires live flag + all promotion gates | `FIN-0003`, `FIN-0004` |
| `financial_system/trading.py` | Order pipeline `proposed → risk gate → policy gate → accepted → filled` with deterministic simulated fills, fees, ledger settlement and position updates; client-order-id idempotency; live orders honestly refused (`live_not_connected`) | `FIN-0002`–`FIN-0004` |
| `financial_system/service.py` | System state: mode (research/paper/live), promotion gates (research → backtest → walk-forward → out-of-sample → paper → risk validation → approved), live enablement with confirmation phrase, emergency stop, terms version | `FIN-0004`, `FIN-0005` |
| `financial_system/marketdata.py` | Provider-neutral `MarketDataAdapter` / `ExchangeAdapter` interfaces, deterministic `SimulatedMarketData`, honest `NullExchangeAdapter` (no live provider connected) | — |
| `financial_system/portfolio.py` | Portfolio valuation (cash, positions, cost basis, unrealised/realised P&L, allocation) with simulated prices | — |
| `financial_system/yieldcalc.py` | Compound-interest projection (monthly/annual/quarterly/semi-annual/daily, contributions, fees, inflation) and DCA backtest — clearly labelled simulated estimates, never guarantees | — |
| `financial_system/auth.py` | PBKDF2-SHA256 passwords, hashed bearer tokens, roles `viewer < trader < admin`, login rate limiting | — |
| `financial_system/store_audit.py` | Hash-chained audit log (tamper-evident) and shared error types | — |
| `financial_system/api.py` | Versioned REST API under `/api/v1` + static dashboard server; input validation, body-size limits, per-token rate limits, CSP/security headers, request metrics, OpenAPI 3.1 document, parameterised SQL everywhere | — |
| `financial_system/reconcile.py` | Daily broker-statement reconciliation against ledger cash movements: matched, mismatched, missing internal/external, persisted runs | accounting policy |
| `financial_system/strategy.py` | Strategy registry (dca/rebalance/grid/manual), per-strategy promotion stages, simulated backtest runs | `FIN-0004` |
| `financial_system/alerts.py` | Risk/policy/emergency alerts with acknowledgement workflow | — |
| `financial_system/reports.py` | Balance sheet: assets = liabilities + equity + retained earnings, per currency | — |
| `financial_system/migrations.py` + `migrations/*.sql` | Versioned schema migrations tracked in `schema_migrations` | — |
| `financial_system/static/index.html` · `styles.css` · `app.js` | **2026/2027 interface system**: glass surfaces over an animated aurora field, bento layout, sidebar shell with mobile drawer, dark/light/auto themes + 5 accent palettes (persisted), canvas market chart + allocation donut, toasts, slide-over detail drawer, ⌘K command palette, skeleton shimmer, focus-visible + reduced-motion support. Ten views: Dashboard, Ledger (+ reconciliation), Trading, Risk & Alerts (+ protections, breaker reset), AI, Strategies, Governance, Simulator, Audit, Admin (users + MFA + metrics) | `docs/USER_GUIDE.md` |
| `financial_system/openapi.json` | OpenAPI 3.1 description served at `/api/v1/openapi.json` | — |
| `financial_system/ai/` | **AI Intelligence engine** (stdlib, deterministic): `features` · `regime` · `models` (logistic champion/challenger, reproducible) · `backtest` (bias guards, next-day execution) · `riskforecast` (VaR/CVaR, FIFO attribution) · `optimizer` (inverse-vol proposal) · `knowledge` (TF-IDF retrieval over the analysed chat-feed documents) · `service` (proposals → human approval → gated execution) | `sources/ai-intelligence-blueprint.md`, `docs/AI_SYSTEM.md` |
| `financial_system/adapters.py` | Provider-neutral `ExchangeAdapter` contract (11 methods), `NullExchangeAdapter` (refuses live with `live_not_connected`), `SimulatedExchangeAdapter` (offline sandbox for contract tests — never a live venue) | handoff req. 8 |
| `financial_system/backup.py` + CLI | Online SQLite backup/restore with integrity check and SHA-256; corrupt files refused | — |
| `financial_system/auth.py` (TOTP) | Optional RFC 6238 MFA: enroll → activate → login with code → disable | handoff req. 23 |

### REST API (`/api/v1`)

| Method | Path | Role | Purpose |
| --- | --- | --- | --- |
| GET | `/health` | public | status, mode, live flag, emergency stop, adapter state |
| POST | `/auth/login` · `/auth/logout` | public / any | session token (hashed at rest) |
| GET | `/me` | viewer | current user |
| GET / POST | `/accounts` | viewer / trader | chart of accounts with balances / create account |
| GET | `/accounts/{code}/ledger` | viewer | account postings |
| GET / POST | `/journal-entries` | viewer / trader | list / post balanced entry (idempotent `ref`) |
| GET | `/journal-entries/{id}` | viewer | entry with postings |
| POST | `/journal-entries/{id}/reverse` | trader | linked reversal (once only) |
| GET | `/reports/trial-balance` · `/reports/balances` | viewer | trial balance (per currency) / balances |
| GET | `/instruments` · `/prices/{symbol}` · `/prices/{symbol}/candles` · `/rates/{base}/{quote}` | viewer | simulated market data & FX |
| GET / POST | `/orders` | viewer / trader | list / place risk-and-policy-gated order |
| GET | `/orders/{id}` · POST `/orders/{id}/cancel` | viewer / trader | order detail / cancel resting limit order |
| GET | `/portfolio` | viewer | valuation snapshot |
| GET | `/risk/status` · `/risk/limits` | viewer | risk snapshot / limits |
| PUT | `/risk/limits` | admin | change a limit (audited, old → new; AI-originated changes refused) |
| GET | `/system/state` | viewer | mode, live flag, gates, terms version |
| POST | `/system/mode` | admin | switch research/paper/live (live only when enabled) |
| POST | `/system/promotion` | admin | complete/re-open a promotion stage |
| POST | `/system/live-mode` | admin | enable (requires `ENABLE LIVE` + all gates) / disable |
| POST | `/system/emergency-stop` | trader+ / admin to release | halt all new orders, preserve history |
| POST | `/system/terms` | admin | record terms version with disclosure acknowledgement |
| GET | `/audit` · `/audit/verify` | viewer | audit records / hash-chain verification |
| GET / POST | `/reconciliation` | viewer / trader | reconciliation runs / reconcile ledger vs broker statement |
| GET / POST | `/strategies` · GET `/strategies/{id}` · PUT `/strategies/{id}/params` · POST `/strategies/{id}/stages` · POST `/strategies/{id}/backtest` | viewer / trader / admin | strategy registry, promotion stages, simulated backtests |
| GET | `/backtests` | viewer | backtest runs |
| GET / POST | `/alerts` · POST `/alerts/{id}/acknowledge` | viewer / trader+ | risk & governance alerts |
| GET / POST | `/users` · PUT `/users/{id}/role` · PUT `/users/{id}/disabled` | admin | user administration |
| GET | `/reports/balance-sheet` | viewer | accounting equation per currency |
| GET / POST | `/auth/mfa` · `/auth/mfa/enroll` · `/auth/mfa/activate` · `/auth/mfa/disable` | any | TOTP MFA status and enrollment; login takes `totp_code` when enabled |
| PUT | `/positions/{symbol}/protection` | trader | set stop-loss / take-profit for an open position |
| POST | `/risk/protections/evaluate` | trader | evaluate protections against simulated prices, place deterministic paper sells |
| POST | `/risk/circuit-breaker/reset` | admin | reset a tripped drawdown circuit breaker (audited) |
| GET | `/meta` · `/metrics` · `/ready` · `/openapi.json` | viewer / public | build metadata, counters, readiness, OpenAPI 3.1 |
| POST | `/yield/projection` · `/backtests/dca` | viewer | simulated projections & backtest |
| GET | `/ai/status` · `/ai/features/{symbol}` · `/ai/regime/{symbol}` · `/ai/analyze/{symbol}` · `/ai/risk-forecast/{symbol}` · `/ai/attribution` · `/ai/optimize` · `/ai/hypotheses` · `/ai/research/{symbol}` | viewer | AI analysis, forecasts, attribution, allocation proposal, research note with citations |
| POST | `/ai/backtests` · `/ai/experiments` · `/ai/ask` | viewer / trader+ | realistic simulated backtests; reproducible challenger training; extractive Q&A over the chat-feed documents |
| GET / POST | `/ai/models` · `/ai/models/{id}` · POST `/ai/models/{id}/promote` | viewer / admin | model registry (champion/challenger/archived); admin-only promotion |
| GET / POST | `/ai/proposals` · GET `/ai/proposals/{id}` · POST `/ai/proposals/{id}/approve` · `/reject` · `/execute` | viewer / trader+ | **AI proposes only**: proposal with risk + policy previews, human approval, then gated execution as `proposed_by="ai"` |

### Governance rules enforced in code (and tested)

1. Unbalanced journal entries and cross-currency imbalances are rejected; posted entries are immutable.
2. Replaying an idempotency reference returns the original entry/order; a different payload with the same reference is a conflict.
3. Every order passes **risk** then **policy** before acceptance — including AI-originated orders.
4. An AI-proposed LIVE order without a human approval reference is rejected by policy.
5. AI cannot modify live risk limits (403) and cannot self-promote a strategy.
6. LIVE mode is off by default; enabling it requires an admin, the exact confirmation phrase, and all seven promotion gates complete.
7. Re-opening any promotion gate automatically disables live mode.
8. The emergency stop blocks new orders immediately, is audited, and can only be released by an admin.
9. Every state-changing action appends to a SHA-256 hash-chained audit log; tampering with any row is detected.
10. Live orders are refused with `live_not_connected` — **no real exchange adapter is connected in this build.** A `SimulatedExchangeAdapter` implements the full 11-method adapter contract for offline contract tests and labels everything as a simulated sandbox.
11. Drawdown from peak equity above `max_drawdown_pct` trips a **circuit breaker**: buys are refused, a critical alert is raised, and only an admin can reset it (audited).
12. Asset-class concentration above `max_asset_class_pct` is refused by the risk engine (limit change admin-only, audited).
13. Stop-loss / take-profit protections trigger deterministic paper sells when simulated prices breach them.
14. TOTP MFA (RFC 6238) can be enabled per account; login then requires the 6-digit code.
15. Backup/restore uses SQLite's online backup API with `PRAGMA integrity_check` and SHA-256; restore refuses corrupt files.
16. **AI proposes only**: every AI proposal carries rationale, regime, confidence, citations and deterministic risk + policy previews; nothing executes without human approval; execution is submitted as `proposed_by="ai"` and still passes the risk and policy gates; AI live proposals need an admin and remain refused while no live adapter is connected.
17. The AI cannot change limits, modes, promotion gates or model status; only an admin promotes a champion model; the first model per name bootstraps as champion so predictions exist.

#### Realtime, metrics and ops snippets

```bash
curl -s localhost:8080/metrics | grep financial_system_        # Prometheus text (public, no sensitive data)
curl -s localhost:8080/api/v1/health | python3 -m json.tool    # liveness + honest capability flags
python3 -m financial_system backup --db data/financial.db --out backups/fin.db
python3 scripts/demo_tour.py                                   # in-process guided tour (no server)
# WebSocket: GET /ws (Upgrade: websocket) → hello frame, then JSON events (order.filled, alert.created)
```

## Honest limitations (by design)

- **Market data is simulated.** Prices, FX rates, fees and slippage are deterministic reference values for paper mode and tests — not live market facts.
- **No live trading.** LIVE is gated end-to-end and the full `ExchangeAdapter` contract (11 methods) is defined, but the production adapter is `NullExchangeAdapter`; any live order is rejected with `live_not_connected`. `SimulatedExchangeAdapter` exists only for offline contract tests and labels everything simulated.
- **No profit guarantees.** Projections and backtests are labelled `simulated: true, guaranteed: false`; past performance is not claimed as predictive.
- **Single-process SQLite slice.** The schema is portable to PostgreSQL and the service boundaries (ledger / risk / policy / trading / portfolio / system / reconciliation / strategy / alerts / reports / adapters / backup) are separated, but this slice is not a hardened production deployment and is not regulatory-approved.
- **Compliance is a draft.** Terms versioning and disclosure acknowledgement exist; jurisdiction-specific assessments remain open (see `sources/financial-system-specification.md` §14).
- **AI limits.** Models are tiny linear models trained on simulated data; validation accuracy is not market skill. Document Q&A is TF-IDF extractive retrieval with citations — not an LLM, no network calls. Backtests are long-only daily bars with a one-day lag and no covariance/mean-variance model. Nothing is financial advice.
- **Ops gaps listed honestly** in `docs/DEPLOYMENT.md`: TLS terminates at a reverse proxy; managed PostgreSQL, external secret manager, independent penetration test and regulatory sign-off are not done. Security model: `docs/SECURITY.md`; incident procedures: `docs/RUNBOOK.md`; walkthrough: `docs/USER_GUIDE.md`.

## Interface (2026/2027 design system)

A self-contained, dependency-free interface (`static/index.html`, `static/styles.css`, `static/app.js`) with a strict CSP (`script-src 'self'`):

- **Themes** — dark, light and auto (system preference) plus five accent palettes (Aurora, Cyan, Emerald, Amber, Magenta); persisted in `localStorage`, applied before first paint via tokens and a `prefers-color-scheme` fallback.
- **Surfaces** — glass cards (`backdrop-filter` blur + saturate) floating over an animated aurora gradient; bento grid (3 → 2 → 1 columns) with stat tiles, sticky glass top bar and a sidebar shell that becomes a slide-in drawer under 900 px.
- **Charts** — dependency-free canvas charts with HiDPI scaling: simulated market line chart (90 daily candles) and an allocation donut with centre total and legend, redrawn on resize/theme change.
- **Interaction** — ⌘K / Ctrl+K **command palette** (jump to views + actions), toast notifications with progress bars, slide-over **detail drawer** for proposal/result JSON, drawdown meter, focus-visible rings, `prefers-reduced-motion` support.
- **Proper executive dashboard** — hero bar (greeting, auto-refresh off/10/30/60s, last-updated, ＋ Snapshot, ■ Emergency stop), six KPI tiles with delta chip + sparkline, equity curve from snapshots with TWR/vol/Sharpe/max-DD meta (falls back to simulated BTC market), allocation donut, drawdown gauge + risk-limit utilisation bars, AI insight card with P(up) bar and one-click proposal, persistent watchlist with per-symbol sparklines, market movers (1d/7d/30d), open positions, unacknowledged alerts feed, merged order + audit activity feed, and service health. Backed by new `equity_snapshots` (auto-recorded on every fill + manual `POST /api/v1/portfolio/snapshot`) and `GET /api/v1/reports/performance`.

---

## The AI Intelligence layer

Built from the documents derived from the analysed AI chat feeds — `sources/ai-intelligence-blueprint.md` traces every AI requirement to the Genesis financial handoff (requirements 4–9, 20, 22, 25, 26, 32) and the absorbed "Financial AI System Build" conversation. Full design: [`docs/AI_SYSTEM.md`](docs/AI_SYSTEM.md).

| Capability | Endpoint | Notes |
| --- | --- | --- |
| Features (no look-ahead) | `GET /api/v1/ai/features/{symbol}` | momentum 10d/30d, SMA gap, RSI14, 20d vol, z-score, drawdown |
| Regime + anomaly | `GET /api/v1/ai/regime/{symbol}` | trend / volatility / anomaly with written reasons, "not a forecast" |
| Combined analysis | `GET /api/v1/ai/analyze/{symbol}` | features + regime + VaR forecast + champion-model prediction |
| Risk forecast | `GET /api/v1/ai/risk-forecast/{symbol}` | historical VaR95/VaR99/CVaR95 on simulated prices |
| Backtest | `POST /api/v1/ai/backtests` | momentum / mean_reversion / dca / buy_hold; fees, spread, slippage, next-day execution, OOS split, `bias_guards` list, Sharpe/Sortino/DD/win-rate/profit-factor/alpha |
| Reproducible learning | `POST /api/v1/ai/experiments`, `GET /api/v1/ai/models` | logistic direction model; seed + data hash + weights + chronological validation; challenger stays challenger until an **admin** promotes it |
| Portfolio | `GET /api/v1/ai/optimize`, `GET /api/v1/ai/attribution` | inverse-vol allocation proposal capped by asset-class limit (no orders); FIFO realised + unrealised P&L per symbol |
| Document Q&A | `POST /api/v1/ai/ask`, `GET /api/v1/ai/research/{symbol}` | TF-IDF **extractive** retrieval with citations from the chat-feed documents and generated specs — no LLM |
| Proposals | `POST /api/v1/ai/proposals` → approve/reject → execute | rationale, regime, confidence, citations, risk + policy previews; **human approval required**; execution goes through the deterministic gates as `proposed_by="ai"` |

The dashboard **AI** tab exposes all of the above (analysis, proposals with Approve/Reject/Execute, training & promotion, backtests, document Q&A, optimiser, attribution).

---

## Blocker-removal pass (v5.1.0)

29 of 30 backlog items are now implemented or configurable (see `benchmarks/backlog.json`): trailing stops & cancel/replace, walk-forward optimisation, inverse-vol/min-variance/max-Sharpe/HRP optimisers, two-phase pending ledger entries + atomic chains, plain-text ledger export/import + query, ledger rules, CSV/OFX/QIF statement import, UK-style CGT report, stdlib PDF tear sheet, signed webhook outbox + dispatch + SMTP/Telegram adapters, in-app notifications, market-provider switch + Binance public/signed adapter (tested vs local stub), provider key vault with rotation, read-only Ethereum JSON-RPC balances, FIX 4.4 + ISO 20022 pain.001 builders, option chain + American binomial, yield-curve bootstrap, seeded FIRE Monte Carlo, lexicon sentiment, anomaly scoring, toy market-making backtest, WebSocket `/ws` event stream, Prometheus `/metrics`, Kubernetes manifests, PostgreSQL schema exporter. Environment-blocked and documented honestly: PostgreSQL runtime driver, OCR, real-venue live certification, in-process multi-tenancy/HSM-WORM.

---

## Competitive benchmark & abstracted mechanisms

Evidence-based comparison against 14 open-source financial/trading/quant systems (GitHub metadata and README keyword scans), closed products (Bloomberg Terminal, LSEG, FactSet, TradingView, IBKR/Alpaca, exchanges, Stripe/Plaid — public product knowledge, not fetched), standards (FIX, ISO 20022, Open Banking, ERC-20/4626/4337, OpenAPI, OAuth, TOTP, webhooks), patents (4 Google Patents queries) and 40 fiction/theory/game topics (design prompts only, never factual sources). Full report: [`benchmarks/COMPETITIVE_BENCHMARK.md`](benchmarks/COMPETITIVE_BENCHMARK.md); matrix: [`benchmarks/feature-matrix.md`](benchmarks/feature-matrix.md); backlog: [`benchmarks/backlog.json`](benchmarks/backlog.json); raw evidence in `benchmarks/research/`.

### Adopted in v5.0.0 (migration `006_benchmark`, `financial_system/analytics.py`)

| Mechanism | Abstracted from | Endpoint |
| --- | --- | --- |
| Stop & stop-limit orders, TIF gtc/day/ioc/fok, expiry, trigger evaluation, risk at stop price | IBKR/Alpaca, FIX, freqtrade | `POST /api/v1/orders` (`stop_price_minor`, `time_in_force`), `POST /api/v1/orders/evaluate-triggers` |
| Simulated order book (bids/asks/spread/mid) | exchanges, EVE/auction theory, hummingbot | `GET /api/v1/market/orderbook/{symbol}` |
| Bond pricer: clean/dirty price, accrued, YTM solver, Macaulay/modified duration, convexity, DV01 | QuantLib, Bloomberg | `POST /api/v1/analytics/bond` |
| Option pricer: Black-Scholes price, delta, gamma, theta, vega, rho, implied volatility | QuantLib, Bloomberg | `POST /api/v1/analytics/option` |
| Correlation matrix, portfolio VaR95/99/CVaR95, Kelly fraction, risk of ruin | pyfolio, risk theory, Kaiji/gambling theory | `GET /api/v1/analytics/risk` |
| Named + custom stress scenarios | Margin Call / Black Swan practice, risk desks | `POST /api/v1/analytics/stress`, `GET /api/v1/analytics/scenarios` |
| FIRE projection | ghostfolio, FIRE community | `POST /api/v1/analytics/fire` |
| Feature screener over deterministic features | OpenBB, TradingView | `GET /api/v1/analytics/screener` |
| User alert rules (price/drawdown/VaR) with dedupe | Bloomberg, TradingView, freqtrade | `GET/POST/DELETE /api/v1/alert-rules`, `POST /api/v1/alert-rules/evaluate` |
| Dividend ledger posting (idempotent, balanced) | ghostfolio, brokerages | `POST /api/v1/ledger/dividend` |
| CSV export (orders/positions/trial-balance/snapshots/journal) | OpenBB, ghostfolio, firefly-iii | `GET /api/v1/reports/export?dataset=…` |
| Analytics tab in the dashboard | — | `static/` Analytics view (order book, bond, option, risk, stress, FIRE, screener, rules, dividend, export) |

Honest backlog (not implemented — registered in `benchmarks/backlog.json`, 30 items): real broker/exchange
connectors and websocket streaming, two-phase pending ledger transfers, mean-variance/Black-Litterman/HRP
optimisation, walk-forward hyperopt, trailing stops/cancel-replace, signed webhooks + notifications,
transaction rule engine, tax lots/UK CGT, PDF tear sheets, OCR/OFX import, multi-tenant isolation,
PostgreSQL store, FIX/ISO 20022 messaging, on-chain DeFi adapters.

---

## The knowledge base (how the spec becomes the build)

The finance corpus in `sources/` (including the verbatim Genesis handoff and conversation, and the derived specification) is processed by the `ekae` pipeline:

```
sources/ + financial_system/ + registries/legacy-financial-requirements.json
   → ingest (67 sources: md, csv, yaml, docx, xlsx, pdf, png, py, sql) with provenance & checksums
   → extract requirements, controls, risks, constraints, decisions, code symbols
   → classify evidence (code = EXISTING_IMPLEMENTATION, never VERIFIED)
   → register 1016 atomic building blocks + 217 requirements (205 source-defined, 6 proposed, 5 legacy FIN ids)
   → map 40 architecture layers, build 5,899 typed relationships
   → traceability matrix + gap analysis + 205 specifications + 3 work packages
   → verification: PASS (9/9 integrity checks)
   → curated excerpt committed in knowledge/financial-system/
```

Key results from the committed build:

- **Sources:** 55 discovered — 54 text/code/SQL sources accessible (3 `PARTIAL`: docx/xlsx/pdf best-effort; 51 fully parsed) and 1 binary PNG catalogued `INACCESSIBLE`; every `financial_system/**/*.py` module (AI, analytics, dashboard) and SQL migrations are ingested as `EXISTING_IMPLEMENTATION`.
- **Legacy programme preserved:** `FIN-0001 … FIN-0005` reconciled with original ladder states and `DEPENDS_ON` edges.
- **Implementation linking:** requirements with code references (`LedgerService.post_entry`, `RiskEngine.evaluate_order`, `PolicyEngine.evaluate_order`, `SystemService.enable_live_mode`, `SystemService.set_emergency_stop`, …) are linked to real `EXISTING_IMPLEMENTATION` code blocks via `IMPLEMENTS` edges — **implementation coverage 5/205 (2.4%)**, honestly reported.
- **Not claimed:** testing coverage 0/205, independent verification 0/205, acceptance 0/205 — the knowledge pipeline does not treat its own existence or the app's tests as verification of every requirement.

See `knowledge/financial-system/reports/coverage.md`, `traceability/matrix.md` and `verification/verification_report.md`.

---

## Repository layout

```
financial_system/      full-stack finance app (stdlib + SQLite): services, AI engine (ai/), API, dashboard (static split), migrations, openapi.json
Dockerfile · docker-compose.yml · .env.example   container + local full-stack run
sources/               finance requirement corpus (handoff, conversation, spec, policy, data, fixtures)
registries/            legacy FIN requirement registry (reconciled, never renumbered)
knowledge/financial-system/   curated knowledge base excerpt (showcase.json + reports)
ekae/                  document-to-architecture protocol engine (50 registries, 40 layers)
tests/                 59 engine tests
tests_app/             144 full-stack financial-system tests
scripts/               build_financial_knowledge.py, make_fixtures.py
schemas/               JSON Schemas for SRC, BLK, REQ, relationships, work packages
docs/                  architecture, AI_SYSTEM.md, STATUS.md, ECOSYSTEM_INTEGRATION.md, AGENT_BRIDGE_HANDOFF.md, schemas, learning path, reconciliation note, SECURITY.md, RUNBOOK.md, USER_GUIDE.md, DEPLOYMENT.md
ecosystem/             financial-system-build.package.json (portable ecosystem.knowledge-package/v1 for sibling repos)
benchmarks/            competitive benchmark report, feature matrix, backlog, fetched evidence (research/)
deploy/                Kubernetes manifests + PostgreSQL schema/docs
PROTOCOL.md            protocol section-by-section mapping
.github/workflows/     CI: engine tests, app tests, knowledge build, verification, showcase check
```

## Licence

MIT — see [LICENSE](LICENSE).
