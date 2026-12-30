# Benchmark synthesis — requirements abstracted from comparable systems

Source basis: `benchmarks/COMPETITIVE_BENCHMARK.md`, `benchmarks/feature-matrix.md`,
`benchmarks/backlog.json`, with fetched evidence in `benchmarks/research/` (GitHub GraphQL metadata,
14 README keyword scans, 35 Wikipedia extracts, 4 Google Patents queries; fetched 2026-12-30).
Closed-source systems are recorded as public product knowledge, not fetched.

## 1. Order handling (brokers, FIX, freqtrade, IBKR/Alpaca-class APIs)

The order service must support market, limit, stop and stop-limit orders.

Every stop or stop-limit order must carry a positive stop trigger price and must rest in `accepted`
state until the trigger condition is met against the reference price.

The order service must support time-in-force values gtc, day, ioc and fok; ioc and fok limit orders
that are not immediately marketable must be cancelled with an explicit reason.

Day orders must expire at the end of the trading day and expiry must be applied by the trigger
evaluation endpoint.

A triggered stop-limit order whose limit is not marketable must rest until the limit becomes
marketable, and its trigger must not fire twice.

Pre-trade risk for stop orders must be evaluated at the stop trigger price.

## 2. Market microstructure and analytics (exchanges, QuantLib, pyfolio, Bloomberg-class terminals)

The system must expose a simulated order book with bids, asks, best bid/ask, spread and mid price
for every registered instrument, clearly labelled as a simulated venue.

The system must provide bond analytics: clean and dirty price, accrued interest, yield to maturity
solver, Macaulay and modified duration, convexity and DV01.

The system must provide European option analytics: Black-Scholes price, delta, gamma, theta, vega,
rho and an implied-volatility solver.

The system must provide portfolio risk analytics: a return correlation matrix, portfolio historical
VaR95, VaR99 and CVaR95, a Kelly fraction from realised trades and a risk-of-ruin estimate.

The system must provide deterministic stress tests over named scenarios and custom shocks per asset
class.

The system must provide a FIRE / financial-independence projection from current savings, monthly
contributions, return, spend, withdrawal rate and inflation, labelled as an estimate and never a
guarantee.

The system must provide an instrument feature screener over the deterministic AI features.

## 3. Alerts, ledger operations, export (Bloomberg/TradingView alerts, ghostfolio, firefly-iii)

The system must let users create, list and delete alert rules of kind price_above, price_below,
drawdown_pct_above and var95_above, and evaluate them with acknowledgement-based deduplication.

The system must post dividend income to the double-entry ledger with an idempotent reference,
debiting cash and crediting income, and must keep the trial balance balanced.

The system must export CSV datasets for orders, positions, trial balance, equity snapshots and
journal lines.

## 4. Already implemented common mechanisms confirmed by the benchmark

The system must keep a double-entry multi-currency ledger with immutable entries and idempotent
references, a deterministic risk engine and policy engine gating every order, paper versus live
separation with live disabled by default, hash-chained audit logging, RBAC with TOTP MFA, rate
limiting, reconciliation, equity snapshots with time-weighted return, realistic backtests with bias
guards, reproducible models with champion/challenger promotion, AI proposals with human approval and
retrieved citations, and a themeable dashboard.

## 5. Backlog — not implemented (must not be claimed)

- Constraint: real broker and exchange connectors, websocket streaming and live market data are not implemented; only the adapter contract and simulated sandbox exist.
- Constraint: two-phase pending transfers, linked chains, mean-variance/Black-Litterman/HRP optimisation, walk-forward hyperopt, trailing stops and cancel-replace are not implemented.
- Constraint: signed webhooks, email/Telegram notifications, transaction rule engine, tax lots/UK CGT reporting, PDF tear sheets and OCR/OFX import are not implemented.
- Risk: treating README keyword presence as feature proof would overstate competitor capability; the matrix records mentions only.
- Risk: patents were reviewed at title/abstract level only; no patented process is copied or relied upon.
- Open question: which first real provider should be integrated read-only for Stage 7?
- Decision: fiction, games, conspiracy folklore and "redacted" material are used only as design prompts (human-in-the-loop, kill switches, trust-nothing audit), never as factual sources.
