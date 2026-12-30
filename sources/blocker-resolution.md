# Blocker resolution pass — requirements from the benchmark backlog

The system must support trailing-stop orders that ratchet an extreme price and trigger at a configured percentage.
The system must support cancel/replace (order modification) for open untriggered orders with risk re-evaluation.
The AI engine must provide walk-forward optimisation with parameters chosen only on in-sample folds.
The system must provide inverse-volatility, minimum-variance, maximum-Sharpe and hierarchical risk parity allocation proposals.
The ledger must support two-phase pending entries with commit, void and expiry, excluded from balances until committed.
The ledger must support atomic linked transfer chains.
The system must export and import a plain-text ledger format and query entries by account, amount, description, tag and status.
The system must support deterministic ledger rules that tag entries automatically.
The system must produce a UK-style CGT report using same-day, 30-day and Section 104 pool matching, marked not tax advice.
The system must produce a PDF tear sheet without external libraries.
The system must import CSV, OFX and QIF statements; OCR of scanned statements is not supported offline.
The system must deliver signed webhooks with HMAC-SHA256 and optional SMTP/Telegram channels.
The system must support switching the market data provider to a public HTTP provider and expose signed exchange adapter routing for live mode.
The system must stream events over a minimal WebSocket endpoint and expose Prometheus metrics.
The system must provide a provider key vault with rotation using env master key.
The system must provide read-only Ethereum RPC balance checks, FIX message builders and ISO 20022 pain.001 export.
The system must provide option chains with American binomial pricing, yield-curve bootstrapping, Monte-Carlo FIRE and anomaly scoring.
Constraint: PostgreSQL runtime, OCR, real-venue live certification, in-process multi-tenant isolation and HSM/WORM storage remain environment-blocked and must not be claimed as done.
