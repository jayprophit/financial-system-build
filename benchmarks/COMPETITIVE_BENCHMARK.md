# Competitive benchmark & abstraction register

Date: 2026-12-30 · Method and evidence limits: [`benchmarks/README.md`](README.md) ·
Machine-readable: `research/*.json`, [`feature-matrix.md`](feature-matrix.md), [`backlog.json`](backlog.json).

Question answered: **what do comparable systems do, what are the common/best mechanisms, and does this
build have them?** Each row states the source, the abstracted mechanism, and the honest status
(`implemented`, `partial`, `backlog`, `not applicable/no live`).

---

## 1. Open-source systems (metadata fetched via GitHub GraphQL, 2026-12-30)

| Project | Stars | Licence | Core idea (fetched description) | Best parts abstracted | Status in this build |
| --- | --- | --- | --- | --- | --- |
| **freqtrade** | 58,543 | GPL-3.0 | "Free, open source crypto trading bot" | dry-run/paper mode, backtesting with fees, hyperopt, protections (stoploss guard, cooldown), ROI/stoploss, Telegram alerts, pairlists | paper/backtest/fees/protections: **implemented**; hyperopt/walk-forward + external alerts: **backlog** |
| **hummingbot** | 21,928 | Apache-2.0 | high-frequency crypto trading bots | connector abstraction, order-book/market-making, paper trading, scripts/controllers, rate limits | order book view: **implemented**; market-making/connectors: **backlog** (no live venue) |
| **OpenBB** | 77,184 | NOASSERTION | "Open Data Platform for analysts, quants and AI agents" | provider-agnostic data abstraction, screener, analyst workflow, API/agents, export | screener + provider abstraction + export: **implemented**; multi-vendor data: **backlog** |
| **ghostfolio** | 9,925 | AGPL-3.0 | open-source wealth management | portfolio tracking, allocation, TWR/MWR performance, benchmarks, dividends, FIRE, multi-currency | TWR, allocation, FIRE, multi-currency, dividends: **implemented**; tax lots: **backlog** |
| **firefly-iii** | 25,613 | AGPL-3.0 | personal finances manager | double-entry-ish accounts, rule engine for transactions, recurring transactions, budgets, import/export, multi-currency, webhooks | alerts rule engine + dividend + export: **implemented**; transaction rule engine/webhooks: **backlog** |
| **beancount** | 6,406 | GPL-2.0 | double-entry accounting from text files | strict double-entry invariants, balance assertions, query language, plain-text auditability | double-entry invariants + trial balance + immutable entries: **implemented**; text-ledger import + query DSL: **backlog** |
| **tigerbeetle** | 17,685 | Apache-2.0 | financial transactions database for safety/performance | two-phase (pending) transfers, linked chains, idempotency by design, batch atomicity | idempotency: **implemented**; two-phase pending transfers + linked chains: **backlog** |
| **QuantConnect Lean** | 23,225 | Apache-2.0 | algorithmic trading engine | algorithm framework (Alpha/Portfolio/Risk/Execution), data feeds, research, multi-asset, live+backtest parity | risk/policy/execution separation + backtest bias guards: **implemented**; multi-asset data feeds/live parity: **backlog** |
| **nautilus_trader** | 32,974 | LGPL-3.0 | deterministic event-driven trading engine (Rust) | event bus, order state machine, nanosecond timestamps, backtest-live parity, adapters | event-style audit trail + adapters contract: **partial**; streaming bus: **backlog** |
| **ccxt** | 45,415 | MIT | unified API to 100+ exchanges/prediction markets | unified connector API, symbol normalisation, rate limiter, error normalisation | `ExchangeAdapter` + `MarketDataAdapter` normalisation + rate limits: **partial**; real connectors: **backlog** |
| **QuantLib** | 7,988 | NOASSERTION (BSD-like) | quantitative finance library | day-count conventions, yield curves, bond pricing/YTM/duration/convexity, options/greeks | bond pricer + Black-Scholes/greeks/IV: **implemented** (30/360 day count); curves/calibration: **backlog** |
| **PyPortfolioOpt** | 6,289 | MIT | portfolio optimisation | efficient frontier, Black-Litterman, HRP, risk models | inverse-volatility allocation proposal: **partial**; mean-variance/HRP: **backlog** |
| **cvxportfolio** | 1,355 | GPL-3.0 | portfolio optimisation and back-testing | transaction-cost-aware optimisation, multi-period backtests | transaction costs in backtests + stress: **partial**; convex optimisation: **backlog** |
| **pyfolio** | 6,462 | Apache-2.0 | portfolio & risk analytics | tear sheets, drawdown/rolling metrics, round-trip trade analysis, exposure | TWR/Sharpe/Sortino/maxDD/exposure/Kelly: **implemented**; full tear sheet report: **partial** |

Feature-family keyword scan of all 14 READMEs: see [`feature-matrix.md`](feature-matrix.md).

## 2. Closed / commercial systems (public product knowledge; evidence level `public-knowledge`, not fetched)

| System | Known capabilities worth abstracting | Status here |
| --- | --- | --- |
| **Bloomberg Terminal** (Wikipedia extract fetched) | function codes / command line, security master, market data, news, alerts, portfolio & risk analytics, excel API, chat, audit | command palette (⌘K) ✔, instrument registry ✔, simulated data ✔, alert rules ✔ (v5.0.0), analytics (bonds/options/VaR/stress) ✔ (v5.0.0); news feed, real vendor data, Excel add-in: **backlog** |
| **LSEG Workspace / Refinitiv**, **FactSet** | institutional data, estimates, fundamentals, screening, portfolio attribution | screener ✔, attribution ✔ (FIFO); fundamentals/news: **backlog** |
| **TradingView** | charting, indicators, alerts, paper trading, Pine-like scripting | charting/dashboard ✔, alerts ✔; indicator library/scripting: **backlog** |
| **Interactive Brokers / Alpaca APIs** | paper vs live, order types (market, limit, stop, stop-limit, trailing), TIF (DAY/GTC/IOC/FOK), positions/account, idempotent client order ids | market/limit/stop/stop-limit + GTC/DAY/IOC/FOK ✔ (v5.0.0), paper mode ✔, client order id ✔; trailing stop: **backlog**; live venue: **not connected** |
| **Binance / Coinbase / Kraken** | order books, websocket streams, rate limits, API key permissions (no-withdrawal) | simulated order book ✔, rate limits ✔, no-withdrawal design ✔; websocket/live keys: **backlog** |
| **Stripe Treasury / Plaid / Open Banking** | idempotency keys, versioned API, signed webhooks, account linking, consent | idempotency ✔, versioned API ✔, TOTP MFA ✔; webhooks signing + bank linking: **backlog** |
| **ICE / FIS / Fiserv core banking** | double-entry core, reconciliation, batch settlement, two-phase postings, audit | ledger ✔, reconciliation ✔; two-phase/pending transfers & batch: **backlog** |

## 3. Protocols, standards and data models (Wikipedia extracts fetched where available)

| Standard | Mechanism abstracted | Status here |
| --- | --- | --- |
| **FIX protocol** — real-time exchange of securities transaction information | order state/status model, ExecType-like transitions, TIF, reject reasons, unique order ids | order lifecycle with explicit statuses + reasons + client order ids ✔; FIX engine/session: **backlog** |
| **ISO 20022** | structured payment messages, remittance info, status codes | reconciliation statement lines by reference with matched/mismatched/missing ✔; pain.001/pacs.008: **backlog** |
| **Open Banking (PSD2)** | consent-based account access, third-party provider model | consent/terms versioning ✔; actual account linking: **backlog** |
| **ERC-20 / ERC-4626 / ERC-4337 (DeFi)** | tokenised vault shares, smart-account permissions, approval scoping | crypto instrument registry + policy-gated proposals ✔; on-chain adapters: **backlog** |
| **OpenAPI 3.1** | machine-readable API contract | `financial_system/openapi.json` + `/api/v1/openapi.json` ✔ (v5.0.0 updated) |
| **OAuth 2.x / OIDC** | token-based auth, scopes, refresh | hashed bearer tokens + RBAC ✔; OAuth provider/refresh: **backlog** |
| **RFC 6238 TOTP / 2FA** | time-based one-time codes | TOTP MFA ✔ |
| **Webhooks (HMAC-signed callbacks)** | event delivery + signature verification | outbox/signing: **backlog** (no outbound delivery) |
| **Value-at-Risk / CVaR / Black-Scholes / Kelly criterion** (theory extracts fetched) | tail-risk metrics, option pricing, position sizing | VaR/CVaR symbol+portfolio ✔, Black-Scholes + greeks + IV ✔, Kelly + risk of ruin ✔ (v5.0.0) |

## 4. Patents (Google Patents public query, 2026-12-30)

Only titles/abstract snippets/priority dates were read; no patent is copied or implemented.

| Query | Top results (publication number, priority date) | Mechanism abstracted | Status here |
| --- | --- | --- | --- |
| automated trading risk management limit (136,699 hits) | US7890417B2 *Electronic block trading system* (2007), US8489496B2 *Financial data processing system* (2003), US8799161B2 *Automatically decisioning transaction requests* (2010), US8600867B2 *Assigning responsibility for trade order execution* (2006) | pre-trade risk gating, deterministic decisioning, execution responsibility attribution | deterministic risk+policy gate with reason codes + audit actor ✔; block-trading/attribution reporting: **backlog** |
| portfolio optimization machine learning (47,906) | US12039306B1, US12743727B2 *Machine learning portfolio simulating and optimizing* (2020), US20240212049A1, US12536428B2 *Knowledge graphs in ML decision optimization* (2021) | ML-driven portfolio simulation/optimisation, knowledge graphs | AI backtests + deterministic models ✔, knowledge graph in `ekae` ✔; ML optimiser: **backlog** |
| ledger transaction idempotency double entry (591) | US11971862B1 *Processing transactions with idempotency in real-time ledgers* (2022), US20230262118A1 *Reconciliation of data across permissioned storage*, US20250232054A1 | idempotent ledger posting, reconciliation across stores | idempotency by reference ✔, reconciliation runs ✔; distributed permissioned ledger: **backlog** |
| fraud detection real time payments anomaly (56,948) | US12711511B2 *Network security systems and methods for detecting fraud* (2019), US11715106B2, US11410178B2 | anomaly scoring, real-time message risk scoring | anomaly flag (z-score) in AI regime ✔, alerts ✔; supervised fraud scoring: **backlog** |

## 5. Fiction, film, TV, books, comics, anime, games and theory (design prompts only)

Fetched Wikipedia extracts confirm topic identity; none is a factual source. "Redacted files" and
conspiracy material were used strictly as adversarial/trust-nothing design prompts.

| Source (kind) | Idea abstracted | Where it lives here |
| --- | --- | --- |
| *Foundation* / psychohistory (book series, fetch rate-limited, cited) | scenario modelling, long-horizon forecasting, knowledge continuity | AI regime + forecast, knowledge base, snapshots/performance |
| *Minority Report* (film), *Person of Interest* (TV), *Psycho-Pass* (anime) | machine proposes, human decides; deterministic policy engine with explainable decisions | **AI proposes only** → human approve → policy + risk gates; reason codes; audit |
| *Margin Call* (film) | war-room risk limits, emergency stop, "know your exposure now" | circuit breaker, emergency stop, stress test, drawdown gauge |
| *The Big Short* (film), *The Black Swan* (book) | tail risk, transparency, explainability | VaR/CVaR, stress scenarios, rationale + citations on proposals |
| *Flash Boys* (book), *Liar's Poker* (book), *Trading Places* (film) | latency/order-type awareness, market structure, commodities | order types/TIF (v5.0.0), simulated order book, instrument classes |
| *Steins;Gate* (anime) | look-ahead/time-travel trap in backtests | bias guards: signal uses only prior data, next-day execution, OOS split |
| *Kaiji* (manga), *Liar Game*, gambling theory | risk of ruin, bankroll survival | Kelly fraction + risk-of-ruin endpoint |
| *EVE Online*, auction theory (game/theory) | order books, price discovery, market microstructure | simulated order book bids/asks/spread |
| *Universal Paperclips* (game), *Westworld* (TV), *Ghost in the Shell* (film) | automation limits, kill switches, AI governance | live off by default, admin-only model promotion, emergency stop, approval refs |
| *Minority Report* / CCTV "pre-crime" & redacted-file/leak folklore | tamper-evidence, provenance, distrust of unverified claims | SHA-256 hash-chained audit, unverified-claim detection in `ekae verify`, evidence classes, untrusted-content flagging in ingestion |
| *thinking-fast-and-slow* style bias theory / prospect theory / EMH (theory) | bias guards, loss-aversion framing, honest "no edge" claims | model validation metrics never sold as skill; claims marked simulated; disclaimers everywhere |
| *Trading Places* / commodities films | multi-asset coverage (commodities, crypto, bonds, ETFs) | instrument registry by asset class; bond/option analytics |

## 6. Common mechanisms catalogue (who has it → do we have it)

| Mechanism | Seen in | This build |
| --- | --- | --- |
| Double-entry, multi-currency ledger, immutable postings, reversals, idempotency | beancount, firefly-iii, tigerbeetle, patents | ✔ `ledger.py`, migration 001, tests |
| Deterministic risk engine + policy gates (AI cannot bypass) | Lean, freqtrade protections, hummingbot, patents | ✔ `risk.py`, `policy.py` |
| Paper/ dry-run vs live separation, live off by default | freqtrade, hummingbot, Lean, nautilus, IBKR/Alpaca | ✔ `trading.py`, `adapters.py`, governance |
| Advanced order types (stop, stop-limit) & TIF (GTC/DAY/IOC/FOK) | IBKR/Alpaca, FIX, ccxt | ✔ v5.0.0 |
| Stop-loss / take-profit protections | freqtrade, exchanges | ✔ `evaluate_protections` |
| Circuit breaker from drawdown, concentration limits | firefly/fintech practice, risk theory | ✔ `risk.py` |
| Equity snapshots, TWR, Sharpe/Sortino, max drawdown | pyfolio, ghostfolio | ✔ snapshots + `/reports/performance` |
| Backtesting with fees/spread/slippage, execution lag, OOS, bias guards | freqtrade, Lean, nautilus, cvxportfolio | ✔ `ai/backtest.py` |
| Reproducible model training, champion/challenger registry | handoff req. 6, ML practice | ✔ `ai/models.py` |
| Regime/anomaly detection, features without look-ahead | OpenBB/quant practice | ✔ `ai/features.py`, `ai/regime.py` |
| VaR/CVaR, correlation matrix, stress testing | QuantLib, pyfolio, risk theory | ✔ v5.0.0 `/analytics/risk`, `/analytics/stress` |
| Bond pricing/YTM/duration/convexity, option pricing/greeks/IV | QuantLib, Bloomberg | ✔ v5.0.0 `/analytics/bond`, `/analytics/option` |
| Allocation optimiser (inverse vol; mean-variance/HRP backlog) | PyPortfolioOpt, cvxportfolio | ◐ inverse-vol proposal ✔ |
| FIRE / goal projection, yield/compound projections | ghostfolio, firefly | ✔ `/analytics/fire`, `/yield/projection` |
| Screener over instrument features | OpenBB, TradingView | ✔ `/analytics/screener` |
| Order book view | exchanges, EVE/auction theory, hummingbot | ✔ `/market/orderbook/{symbol}` (simulated) |
| User alert rules (price, drawdown, VaR) with dedupe | Bloomberg, TradingView, freqtrade | ✔ v5.0.0 `/alert-rules` |
| Reconciliation against statements | core banking, ghostfolio | ✔ `/reconciliation` |
| CSV export for analysis | OpenBB, ghostfolio, firefly | ✔ v5.0.0 `/reports/export` |
| Dividend ledger posting | ghostfolio, brokerages | ✔ v5.0.0 `/ledger/dividend` |
| RBAC, hashed tokens, TOTP MFA, rate limits, lockout | firefly, ghostfolio, OAuth/2FA standards | ✔ `auth.py` |
| Tamper-evident audit trail | tigerbeetle, compliance practice | ✔ hash chain + `/audit/verify` |
| Idempotent API keys, versioned API, OpenAPI | Stripe, OpenAPI | ✔ |
| Explainable AI with citations to source documents | OpenBB AI agents, compliance | ✔ `ai/knowledge.py`, proposals carry citations |
| Command palette, themeable dashboard, charts | Bloomberg function codes, TradingView | ✔ UI v4.x |
| Docker packaging, health/readiness, metrics | freqtrade, OpenBB, Lean | ✔ |
| Two-phase pending transfers / linked chains | tigerbeetle | ✗ backlog |
| Websocket streaming / event bus | nautilus, ccxt, exchanges | ✗ backlog |
| Real broker/exchange connectors | freqtrade, hummingbot, ccxt, Lean | ✗ backlog / no live |
| Mean-variance / Black-Litterman / HRP optimisation | PyPortfolioOpt, cvxportfolio | ✗ backlog |
| Tax lots (UK CGT), PDF reports, OCR import | ghostfolio, firefly | ✗ backlog |
| Signed webhooks, email/Telegram notifications | Stripe, freqtrade | ✗ backlog |
| Transaction rule engine (auto-categorise), budgets | firefly-iii | ✗ backlog |
| Multi-tenant isolation, PostgreSQL, streaming, Kubernetes | enterprise platforms | ✗ backlog |

## 7. What was adopted in v5.0.0 (this pass)

Migration `006_benchmark` and `financial_system/analytics.py` add:

1. **Advanced order types & TIF** — `stop`, `stop_limit`, `time_in_force` (`gtc`, `day`, `ioc`, `fok`),
   `stop_price_minor`, `expires_at`, `triggered_at`; `POST /api/v1/orders/evaluate-triggers` triggers
   stops against the simulated price, expires DAY orders, fills triggered stop-limits when marketable.
2. **Order book** — `GET /api/v1/market/orderbook/{symbol}` from the simulated sandbox adapter.
3. **Bond analytics** — `POST /api/v1/analytics/bond`: clean/dirty price, accrued interest,
   YTM solver, Macaulay/modified duration, convexity, DV01.
4. **Option analytics** — `POST /api/v1/analytics/option`: Black-Scholes price, delta, gamma, theta,
   vega, rho, implied volatility solver.
5. **Risk analytics** — `GET /api/v1/analytics/risk`: correlation matrix, portfolio VaR95/99/CVaR95,
   Kelly fraction and risk of ruin from realised paper trades.
6. **Stress tests** — `POST /api/v1/analytics/stress` (named scenarios or custom shocks) and
   `GET /api/v1/analytics/scenarios`.
7. **FIRE projection** — `POST /api/v1/analytics/fire`.
8. **Feature screener** — `GET /api/v1/analytics/screener`.
9. **Alert rules** — `GET/POST /api/v1/alert-rules`, `DELETE /api/v1/alert-rules/{id}`,
   `POST /api/v1/alert-rules/evaluate` (deduplicated alerts, fed by price/drawdown/VaR).
10. **Dividend ledger posting** — `POST /api/v1/ledger/dividend` (idempotent, balanced).
11. **CSV export** — `GET /api/v1/reports/export?dataset=orders|positions|trial-balance|snapshots|journal`.
12. **Dashboard analytics tab** exposing all of the above; Trading ticket extended with stop/stop-limit
    and TIF fields + trigger evaluation button.

Tests: 19 new tests in `tests_app/test_benchmark_features.py` (160 → 179 expected total).

## 8. Backlog (honest — NOT implemented)

See `benchmarks/backlog.json` for the machine-readable list (30 items) with priority and inspiration.
Highlights: real broker/exchange connectors & streaming, two-phase pending ledger transfers,
mean-variance/Black-Litterman/HRP optimiser, signed webhooks + notifications, transaction rules
engine, tax lots/UK CGT report, OCR statement import, walk-forward hyperopt, trailing stops,
multi-tenant isolation, PostgreSQL store, websocket live updates, news/fundamentals data,
PDF tear sheets, on-chain DeFi adapters, FIX engine, Prometheus exporter.
