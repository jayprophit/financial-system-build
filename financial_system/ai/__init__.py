"""AI Intelligence engine for the Financial System Build.

Grounded in the Genesis financial chat-feed documents analysed into `sources/`
(handoff requirements: AI Intelligence engine, self-learning infrastructure,
deterministic risk gating, backtest realism, explainability).

Everything here is deterministic, offline and standard-library only:
  features · regime detection · anomaly detection · reproducible model
  training with champion/challenger promotion · backtester with bias guards ·
  risk forecast (VaR/CVaR) · allocation optimiser · attribution ·
  document retrieval over the analysed chat-feed sources · AI proposals that
  are gated by the deterministic risk & policy engines before any order.

The AI proposes only: it cannot change limits, cannot self-promote a model into
live trading and never bypasses the risk engine.
"""

__version__ = "1.0.0"
