# AI Intelligence System

The financial AI layer is built from the documents derived from the analysed AI chat feeds:
`sources/financial-intelligence-handoff.md`, `sources/financial-ai-system-build-conversation.md`,
`sources/financial-system-specification.md` and the derived blueprint `sources/ai-intelligence-blueprint.md`.

It is deterministic, offline, standard-library only, and honest about what it is:
a small statistical/rule-based research engine on **simulated** data — not an LLM, not advice,
and never allowed to bypass the deterministic risk and policy engines.

## The rule that shapes everything

```
AI proposes → risk-engine preview → policy preview → proposal (status=proposed)
            → HUMAN approval (trader/admin) → execute as proposed_by="ai"
            → risk engine → policy engine → paper fill / policy refusal / risk refusal
```

The AI cannot: place orders directly, change risk limits, change modes, complete promotion gates,
promote its own models, or enable live trading. LIVE AI proposals need an administrator and still fail
with `live_mode_disconnected` / `policy_rejected` while no live exchange adapter is connected.

## Modules (`financial_system/ai/`)

| Module | What it does |
| --- | --- |
| `features.py` | Deterministic features from simulated candles: momentum 10d/30d, SMA20/50 gap, RSI14, 20d annualised volatility, last-return z-score, drawdown from 60d high. No look-ahead: features at day *t* use only candles ≤ *t*. |
| `regime.py` | Rule-based regime classification: trend up/down/sideways, volatility low/normal/high, anomaly (|z| ≥ 2), overbought/oversold — each with written reasons and "not a forecast". |
| `models.py` | Reproducible logistic direction model (`logistic_direction_v1`): zero-init full-batch gradient descent, chronological 80/20 train/validation split, data hash, seed, weights and metrics stored in `ai_models` + `ai_experiments`; champion/challenger registry; **only an admin promotes**; first model per name bootstraps as champion so predictions exist. |
| `backtest.py` | Realistic backtests: strategies `momentum`, `mean_reversion`, `dca`, `buy_hold`; fees + spread + slippage on every trade; **next-day execution lag**; long-only; chronological out-of-sample split; metrics: total return, CAGR, annualised vol, Sharpe, Sortino, max drawdown, Calmar, win rate, profit factor, expectancy, avg win/loss, trades, exposure, turnover, fees, benchmark return, alpha; explicit `bias_guards` list. |
| `riskforecast.py` | Historical VaR95/VaR99/CVaR95 and vol from simulated history; FIFO P&L attribution per symbol (realised + unrealised). |
| `optimizer.py` | Inverse-volatility allocation **proposal** capped by `max_asset_class_pct`; places no orders; no covariance matrix is claimed. |
| `knowledge.py` | Extractive TF-IDF retrieval over the analysed chat-feed documents (`sources/*.md`) and the specifications generated from them (`knowledge/financial-system/specifications/*.md`), with document + heading citations. Explicitly **not** a generative model. |
| `service.py` | Orchestrates the loop; `analyze`, `propose`, `approve`, `reject`, `execute`, `train_challenger`, `run_backtest`, `optimize`, `attribution`, `ask`, `research`, `status`; writes every action to the audit trail. |

## API (`/api/v1/ai/...`)

| Method | Path | Role | Purpose |
| --- | --- | --- | --- |
| GET | `/ai/status` | viewer | engine status, champions, guardrails, disclaimer |
| GET | `/ai/features/{symbol}` · `/ai/regime/{symbol}` · `/ai/analyze/{symbol}` | viewer | features, regime, combined analysis (with champion prediction + forecast) |
| GET | `/ai/risk-forecast/{symbol}` · `/ai/attribution` · `/ai/optimize` · `/ai/hypotheses` | viewer | risk & portfolio analytics (proposal only) |
| POST / GET | `/ai/backtests` | viewer | run / list realistic simulated backtests |
| POST | `/ai/experiments` | trader+ | train a reproducible challenger model |
| GET | `/ai/models` · `/ai/models/{id}` · POST `/ai/models/{id}/promote` | viewer / admin | model registry and admin promotion |
| GET / POST | `/ai/proposals` | viewer / trader+ | list / generate AI proposal (rationale, regime, confidence, citations, risk + policy previews) |
| GET | `/ai/proposals/{id}` | viewer | detail |
| POST | `/ai/proposals/{id}/approve` · `/reject` · `/execute` | trader+ | human approval / rejection / gated execution |
| POST | `/ai/ask` | viewer | extractive retrieval over the analysed documents with citations |
| GET | `/ai/research/{symbol}` | viewer | deterministic research note with citations |

## Grounding in the analysed chat feeds

| Chat-feed requirement (handoff) | Implementation |
| --- | --- |
| AI proposes only; deterministic risk gates every action (req. 5) | `ai/service.py` proposals + previews; execution via `TradingService` with `proposed_by="ai"` and human `approval_ref` |
| Self-learning infrastructure: experiments, model registry, champion/challenger, reproducible training (req. 6) | `ai/models.py`, tables `ai_models`, `ai_experiments` |
| Deterministic risk controls (req. 7) | `risk.py` limits, concentration, drawdown circuit breaker; AI can only preview them |
| Backtest realism and bias guards (req. 20) | `ai/backtest.py` (`bias_guards`, OOS split, lag, costs) |
| Dashboard + versioned REST API (req. 22) | `static/` AI tab, `/api/v1/ai/*`, OpenAPI 3.1 |
| Testing with mocks/simulated data only (req. 26) | `tests_app/test_ai.py` runs offline on simulated prices |
| Explainability and citations to source documents | `ai/knowledge.py`, proposal citations, `/ai/ask`, `/ai/research` |

## Honest limitations

- Models are tiny linear models trained on **simulated** prices; validation accuracy is not market skill.
- Retrieval is TF-IDF extractive search, not an LLM; no generative model or external provider is used.
- No covariance matrix / mean-variance optimiser; the allocation proposal is inverse-volatility with a cap.
- Backtests are long-only, all-in/all-out, daily bars, no latency modelling beyond the one-day lag.
- Everything is labelled `simulated: true`; nothing here is financial advice or a guarantee.
