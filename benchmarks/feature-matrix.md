# Feature family matrix — 14 fetched OSS READMEs vs this build

Source: `research/readme_keyword_matrix.json` (keyword presence in READMEs; mentions, not feature proofs). 'Ours' is the verified state of this repository after v5.0.0.

| Feature family | OSS repos mentioning (of 14) | Repos | This build |
| --- | --- | --- | --- |
| charts_visualisation | 11 | Lean, OpenBB, PyPortfolioOpt, QuantLib, ccxt, firefly-iii … (+5) | yes — dependency-free canvas charts, donut, gauge, sparklines, 2026/27 dashboard |
| import_export_csv | 9 | OpenBB, PyPortfolioOpt, beancount, ccxt, cvxportfolio, firefly-iii … (+3) | yes — CSV export endpoints + exports module; CSV/OFX import on backlog |
| ai_ml_integration | 8 | OpenBB, PyPortfolioOpt, ccxt, firefly-iii, freqtrade, ghostfolio … (+2) | yes — deterministic AI engine (features, regime, logistic models, proposals, retrieval) |
| options_derivatives | 8 | PyPortfolioOpt, ccxt, cvxportfolio, firefly-iii, freqtrade, ghostfolio … (+2) | yes — Black-Scholes price, greeks, implied vol (v5.0.0) |
| backtesting | 7 | Lean, ccxt, cvxportfolio, freqtrade, hummingbot, nautilus_trader … (+1) | yes — ai/backtest.py (fees, spread, slippage, lag, OOS, bias guards) |
| alerts_notifications | 7 | OpenBB, ccxt, firefly-iii, freqtrade, ghostfolio, hummingbot … (+1) | partial — alerts + alert rules; external notification channels (email/telegram/webhooks) on backlog |
| docker_deployment | 7 | Lean, ccxt, firefly-iii, freqtrade, ghostfolio, hummingbot … (+1) | yes — Dockerfile (non-root, healthcheck) + docker-compose |
| testing_ci | 6 | PyPortfolioOpt, cvxportfolio, firefly-iii, freqtrade, nautilus_trader, pyfolio | yes — 160+ tests, GitHub Actions CI incl. docker build |
| paper_trading_dry_run | 5 | ccxt, cvxportfolio, freqtrade, hummingbot, nautilus_trader | yes — paper mode with simulated fills; live refused (NullExchangeAdapter) |
| accounting_ledger_double_entry | 5 | beancount, ccxt, firefly-iii, hummingbot, tigerbeetle | yes — multi-currency double-entry ledger with idempotency and reversals |
| plugin_modular_architecture | 5 | Lean, PyPortfolioOpt, cvxportfolio, hummingbot, nautilus_trader | partial — provider-neutral adapters (market data / exchange); plugin loader on backlog |
| crypto_defi_staking | 5 | beancount, ccxt, cvxportfolio, hummingbot, nautilus_trader | partial — crypto instruments simulated; DeFi/on-chain adapters on backlog |
| multi_currency | 4 | Lean, ccxt, freqtrade, nautilus_trader | yes — per-currency balance enforcement, FX rates, balances per currency |
| portfolio_tracking | 4 | PyPortfolioOpt, cvxportfolio, ghostfolio, pyfolio | yes — positions, allocation, unrealised/realised P&L, snapshots, performance |
| authentication_rbac | 4 | Lean, ccxt, firefly-iii, ghostfolio | yes — PBKDF2, hashed bearer tokens, RBAC viewer/trader/admin, TOTP MFA |
| api_keys_secrets | 4 | ccxt, ghostfolio, hummingbot, nautilus_trader | partial — hashed tokens, no secrets in repo; external provider key vault on backlog |
| broker_exchange_integration | 4 | ccxt, freqtrade, hummingbot, nautilus_trader | no live — adapter contract + simulated sandbox adapter; real providers on backlog |
| goals_fire_projection | 4 | PyPortfolioOpt, ccxt, firefly-iii, ghostfolio | yes — FIRE projection endpoint + yield module (v5.0.0) |
| walk_forward_optimisation | 3 | PyPortfolioOpt, cvxportfolio, freqtrade | partial — OOS split + DCA/momentum/mean-reversion backtests; walk-forward hyperopt on backlog |
| websocket_streaming | 3 | ccxt, hummingbot, nautilus_trader | no — REST polling only; streaming on backlog |
| order_book_market_making | 3 | ccxt, hummingbot, nautilus_trader | partial — simulated order book endpoint; no market-making strategy (backlog) |
| risk_limits | 3 | PyPortfolioOpt, QuantLib, hummingbot | yes — deterministic risk engine limits, concentration, drawdown breaker |
| var_cvar_risk_metrics | 3 | PyPortfolioOpt, ccxt, ghostfolio | yes — VaR95/99, CVaR95 per symbol and portfolio; Sharpe/Sortino/maxDD |
| rate_limiting | 3 | ccxt, ghostfolio, nautilus_trader | yes — login rate limit + per-token API limit |
| live_trading | 2 | Lean, nautilus_trader | no by design — ExchangeAdapter contract, NullExchangeAdapter refuses (live_not_connected) |
| portfolio_optimisation | 2 | PyPortfolioOpt, cvxportfolio | partial — inverse-volatility allocation proposal capped by limits; mean-variance/HRP on backlog |
| benchmark_comparison | 2 | ccxt, nautilus_trader | yes — backtest benchmark vs buy_hold; portfolio performance report |
| rules_and_automation | 2 | ccxt, firefly-iii | partial — alert rules engine (v5.0.0); transaction auto-categorisation rules on backlog |
| audit_logging | 2 | ccxt, nautilus_trader | yes — SHA-256 hash-chained audit log with verification endpoint |
| observability_metrics | 2 | OpenBB, nautilus_trader | yes — /metrics, /ready, structured logs, audit; Prometheus exporter on backlog |
| paper_accounts_multi_user | 2 | ccxt, ghostfolio | partial — multi-user RBAC + paper accounts; full tenant isolation on backlog |
| fixed_income_bonds | 2 | ccxt, ghostfolio | yes — bond pricer: price/YTM/accrued/duration/convexity/DV01 (v5.0.0) |
| order_types_advanced | 1 | ccxt | yes — market, limit, stop, stop_limit + TIF gtc/day/ioc/fok + stop-loss/take-profit protections (v5.0.0) |
| dividends | 1 | ghostfolio | yes — idempotent dividend ledger posting endpoint (v5.0.0) |
| tax_reporting | 0 | — | no — backlog (UK CGT lots/tax lots) |
| time_weighted_return | 0 | — | yes — TWR from equity snapshots (/reports/performance) |
| idempotency | 0 | — | yes — ledger refs, client_order_id, ai-proposal ids, dividend refs |
| batch_atomicity | 0 | — | partial — BEGIN IMMEDIATE transactions; two-phase pending transfers on backlog |

## Summary
- Families with any OSS presence: 34/39
- Families fully implemented here: 24; partial: 10; not implemented (honest backlog/live): 4
