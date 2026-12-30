# User guide

## Sign in

1. Seed the demo database: `python3 -m financial_system seed-demo --db data/financial.db`
2. Start the server: `python3 -m financial_system serve --db data/financial.db`
3. Open `http://127.0.0.1:8080` and sign in (`admin@example.test` / `admin-pass-123` for the demo admin).

The header always shows the current mode, whether LIVE is enabled, emergency-stop state and unacknowledged alert count.

## Interface (2026/2027 themes)

- **Theme**: the ◐ button cycles dark → light → auto (auto follows the device). The accent select next to it switches between Aurora, Cyan, Emerald, Amber and Magenta. Both choices are remembered on the device.
- **Command palette**: press ⌘K / Ctrl+K (or the ⌘K button in the top bar) to jump to any view or run quick actions such as Refresh, Emergency stop, Toggle theme or Ask the analysed documents.
- **Layout**: the sidebar becomes a slide-in drawer on narrow screens (☰ button). Cards use a responsive bento grid; tables scroll horizontally on phones.
- **Detail drawer & toasts**: every action pops a toast (success/warn/error) and JSON results can be inspected in a slide-over drawer (Esc closes it).
- **Charts**: the Dashboard shows a simulated 90-day market chart for the selected instrument and an allocation donut of portfolio value.

## The dashboard (home)

The Dashboard is an executive overview built from live API data:

- **Hero bar** — greeting, auto-refresh (off / 10s / 30s / 60s), last-updated time, **＋ Snapshot** (records an equity snapshot; fills also record one automatically) and **■ Emergency stop**.
- **KPI tiles** — Equity (with delta chip and 30-point sparkline), Cash, Positions value, Unrealised P&L, Realised P&L, Drawdown (vs peak and limit).
- **Equity curve** — from equity snapshots with a range selector and TWR / vol / Sharpe / max-drawdown meta from `/api/v1/reports/performance`; falls back to the simulated BTC market when fewer than two snapshots exist.
- **Allocation donut** — portfolio value by symbol/asset class with centre equity total and legend.
- **Risk panel** — drawdown gauge vs limit, circuit-breaker badge, utilisation bars for open orders, daily loss, drawdown and largest-position concentration.
- **AI insight** — regime chips, VaR, model confidence and P(up)/P(down) bar for the chosen symbol, with **Propose trade** (creates a paper AI proposal, still requiring approval in the AI tab).
- **Watchlist** — add/remove symbols; each row shows a 14-day sparkline, price and change (saved in the browser).
- **Market movers** — 1d / 7d / 30d change for every simulated instrument.
- **Open positions, Alerts, Activity, Service health** — positions table, unacknowledged alerts feed, merged order + audit activity feed, health/readiness rows and quick actions.

## Analytics tab and advanced orders

- **Trading ticket**: order types `market`, `limit`, `stop`, `stop_limit`; time-in-force `gtc`, `day`, `ioc`, `fok`; stop trigger price field. Stop/stop-limit orders rest as `accepted` until **Evaluate stop triggers & expiries** (also expires DAY orders) triggers them against the simulated price — a triggered stop-limit whose limit is not marketable rests until it is.
- **Analytics tab**: simulated **order book**; **bond pricer** (clean/dirty price, accrued interest, YTM solver from a price, Macaulay/modified duration, convexity, DV01); **option pricer** (Black-Scholes call/put greeks + implied volatility from a market price); **risk analytics** (correlation matrix, portfolio VaR95/99/CVaR95, Kelly fraction and risk of ruin); **stress test** scenarios; **FIRE projection**; **feature screener**; **alert rules** (price above/below, drawdown %, VaR %) with evaluation; **dividend posting** to the ledger; **CSV export** (orders, positions, trial balance, snapshots, journal).
- Benchmark evidence and the honest backlog live in `benchmarks/` (see `benchmarks/COMPETITIVE_BENCHMARK.md`).

## v5.1/v5.2 additions in the UI

- **Ledger → Reports & exports**: CGT report (tax year e.g. `2026/27`), **PDF tear sheet** download, **plain-text ledger** download.
- **Risk → Anomaly check**: score an amount (and optional symbol) against ledger history and order velocity.
- **AI tab**: **walk-forward** optimisation (momentum / mean-reversion), **sentiment** scoring (headlines, one per line), **option chain** (Black-Scholes + American binomial), **Monte-Carlo FIRE** (seeded, deterministic).
- **Analytics tab**: **portfolio optimiser** (`inverse_vol`, `min_variance`, `max_sharpe`, `hrp`), **yield-curve** bootstrap (JSON list of deposit/par instruments), **market-provider switch** (`simulated` / `binance_public`), **provider key vault** store/rotate (admin; requires `FIN_MASTER_KEY`).
- `python3 -m financial_system seed-demo` also creates a demo strategy, alert rule, snapshot and notification so each tab has data immediately.

## Tabs

- **Dashboard** — portfolio valuation (simulated prices), equity, P&L, service health and readiness, quick refresh and quick emergency stop.
- **Ledger** — chart of accounts with balances, trial balance, balance sheet (assets = liabilities + equity + retained earnings), post a balanced journal entry (idempotent reference), reconcile against broker statement lines, recent journal entries.
- **Trading** — order ticket (market/limit, buy/sell, paper/research/live, human/AI proposer) that passes through the risk engine and policy engine before acceptance; order list with rejection reasons; simulated instrument prices.
- **Risk & Alerts** — equity, peak equity, drawdown, realised P&L today, open orders; live risk limits; admin limit editor; position protections (stop-loss / take-profit) and paper evaluation; circuit-breaker status and admin reset; alerts with acknowledgement.
- **Strategies** — create a strategy (dca/rebalance/grid/manual), see its seven promotion stages, run a simulated backtest (automatically completes the `backtest` stage), review backtest runs.
- **Governance** — system state, mode switch (admin), emergency stop (activate: trader+; release: admin), live-mode enablement (admin + exact phrase `ENABLE LIVE` + all gates), global promotion gates, terms version with disclosure acknowledgement.
- **Simulator** — compound-interest projection (principal, rate, years, contributions; labelled estimate, never a guarantee) and DCA backtest over simulated prices.
- **Audit** — hash-chain verification status and recent audit records.
- **Admin** — user list/create, MFA (TOTP) enrollment for your own account, process metrics. Role changes and disabling users are via `PUT /api/v1/users/{id}/role|disabled`.

## MFA

Admin tab → **Enroll MFA** shows a secret and `otpauth://` URI; add it to an authenticator app, enter the 6-digit code and **Activate**. From then on login requires the code. Disable with a current code.

## Interpreting results honestly

- Prices, FX, fees and slippage are **simulated**; portfolio and P&L are simulated valuations.
- LIVE mode can be enabled only through governance, but **no exchange adapter is connected**: live orders are accepted for routing only by a simulated sandbox adapter and refused by default (`live_not_connected`).
- Backtests and yield projections are estimates on simulated data; they do not predict returns and are not advice.
- Coverage of the specification is reported honestly in `knowledge/financial-system/reports/coverage.md`.
