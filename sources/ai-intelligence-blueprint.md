# AI Intelligence Engine — blueprint derived from the analysed AI chat feeds

Status: derived engineering blueprint (2026-12-29). Basis: `sources/financial-intelligence-handoff.md`
confirmed requirements 4, 5, 6, 7, 8, 9, 20, 22, 25, 26, 32 and `sources/financial-ai-system-build-conversation.md`;
realised as `financial_system/ai/`. Nothing in this document is a claim of live market capability.

## 1. Role in the financial system

The AI Intelligence engine must be a cooperating engine alongside Capital, Portfolio, Trading, Yield,
Risk, Execution and Learning/Simulation.

The AI must propose only. It must never place unrestricted orders, never modify its own live risk limits,
never promote itself into live trading and never hold exchange credentials.

The operating loop must be: observe → understand → simulate → learn → recommend → risk-check → human
approval → execute → monitor → reconcile → learn.

## 2. Feature store and regime understanding

The AI engine must compute deterministic features from market data: momentum (10d, 30d), moving-average
gap (SMA20 vs SMA50), RSI14, annualised realised volatility and last-return z-score.

Features must never use future data; each feature at day t must use only candles with date at or before t.

The AI engine must classify regimes: trend (up/down/sideways), volatility (low/normal/high) and anomaly
flags, each with a written reason, and must label the price source as simulated unless a real provider is
connected.

## 3. Self-learning infrastructure

The AI engine must maintain a model registry with champion/challenger status and must record every training
experiment with its parameters, seed, data hash and metrics.

Training must be reproducible from the stored seed, feature list and data hash.

The AI engine must evaluate a challenger on a chronological validation split before it can be promoted, and
only an administrator may promote a model to champion.

The AI engine must not promote itself and must record the previous champion when a promotion happens.

## 4. Strategy hypotheses and realistic backtesting

The AI engine must express strategies as explicit, deterministic hypotheses (trend following, mean
reversion, DCA, buy-and-hold benchmark).

Backtests must apply fees, spread and slippage and must execute at the next day's price after the signal.

Backtests must report bias guards, an out-of-sample split and, at minimum, total return, CAGR,
annualised volatility, Sharpe, Sortino, maximum drawdown, win rate, profit factor, expectancy, exposure,
turnover, fees and benchmark comparison.

The backtester must never claim live performance and must label every result as simulated.

## 5. Risk forecasting and portfolio optimisation

The AI engine must provide historical VaR95, VaR99 and CVaR95 forecasts from the simulated price history
and must state the method and its limitations.

The AI engine must propose allocations using inverse-volatility weights capped by the deterministic
asset-class concentration limit, and must not place orders or change limits.

The AI engine must report realised and unrealised P&L attribution per symbol using a FIFO replay of
filled paper orders.

## 6. Proposals, approval and execution

Every AI proposal must carry a rationale, regime label, confidence score, citations to the analysed chat-feed
documents, a deterministic risk-engine preview and a policy preview.

An AI proposal must remain `proposed` until a human trader or administrator approves it; rejection must be
recorded.

Execution of an approved proposal must submit the order as `proposed_by="ai"` with a human approval
reference, and the order must pass the deterministic risk engine and policy engine like any other order.

Live-mode AI proposals must require an administrator actor and a recorded approval reference, and must still
be refused while no live exchange adapter is connected.

## 7. Knowledge and explainability

The AI engine must provide extractive retrieval over the documents derived from the analysed AI chat feeds,
with citations, and must state that no generative model is used.

Research notes must be composed deterministically from features, regime rules, risk forecasts and retrieved
sources, and must never be presented as financial advice.

## 8. Observability and testing

Every AI action (experiment, backtest, proposal, approval, rejection, execution, model promotion) must be
written to the audit trail.

The AI engine must be testable offline with simulated data and deterministic seeds; no test may require a
real exchange or an external model provider.

## 9. Constraints

- Constraint: the AI engine must not promise returns or claim predictive accuracy beyond its validation metrics.
- Constraint: the first AI implementation must use the Python standard library only.
- Risk: a model trained on simulated prices may learn artefacts of the simulator; validation metrics must not be presented as market skill.

## 10. Open questions

- Open question: which external model provider, if any, should power future semantic analysis stages?
- Open question: what data licensing is required before training on real market history?
