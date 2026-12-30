# Benchmark research — method, evidence and limits

This folder records the competitive/benchmark exercise requested for the build: comparing the
Financial System Build against similar open-source and closed systems, standards, patents and
creative/theoretical sources, abstracting the reusable mechanisms, and tracking what was adopted.

## What was fetched (2026-12-30)

| Evidence | Source | Location |
| --- | --- | --- |
| 14 open-source project records (stars, licence, language, description, last push) | GitHub GraphQL API (authenticated app sign-in) | `research/oss_metadata.json` |
| 14 README files (341 KB) keyword-scanned for 39 feature families | `raw.githubusercontent.com` | `research/readmes/*.md`, matrix in `research/readme_keyword_matrix.json` |
| 40 topics (closed terminals, protocols, theory, fiction, games) — 35 short encyclopaedia extracts, 5 rate-limited and cited by title only | Wikipedia REST summary API | `research/wiki_summaries.json` |
| 4 Google Patents queries, top 8 results each (publication number, title, priority date, URL) | `patents.google.com` public XHR endpoint | `research/patents.json` |
| Closed-source products (Bloomberg Terminal, LSEG Workspace, FactSet, TradingView, IBKR/Alpaca, Binance/Coinbase/Kraken, Stripe Treasury/Plaid, ICE/FIS) | **public product knowledge — not machine-fetched** | this document, clearly labelled |

## Honest limitations of the evidence

- README keyword counts show **mentions**, not feature depth or quality. A high count for
  "options" may reflect a roadmap heading.
- Star counts and licences were fetched once; they change.
- Closed-source systems cannot be inspected; their rows describe publicly known capabilities
  only and carry evidence level `public-knowledge`.
- Wikipedia extracts are 1-3 sentence summaries; 5 fictional topics were rate-limited during
  fetching (`EVE_Online`, `Universal_Paperclips`, `Foundation_series`, `Trading_Places`,
  `Prospect_theory`) and are listed by title with that note.
- Patents were read at the level of title/abstract snippet, not claims; no patent is copied or
  implemented — only general mechanisms (idempotency in ledgers, risk gating) were already
  independently designed in this build.
- Nothing from fiction, conspiracy material or "redacted" folklore is treated as a factual source.
  They are used only as design prompts (threat modelling, explainability, human-in-the-loop).

## Feature family frequency across the 14 fetched READMEs

See `research/readme_keyword_matrix.json` and `feature-matrix.md`. Top families by presence:
charts/visualisation (11/14), import/export (9/14), AI/ML mentions (8/14), options/derivatives
(8/14), backtesting (7/14), alerts (7/14), docker (7/14), testing/CI (6/14), paper/dry-run (5/14),
double-entry ledger (5/14), plugins (5/14), crypto/DeFi (5/14), multi-currency (4/14),
portfolio tracking (4/14), auth/RBAC (4/14), API-key security (4/14), exchange integration (4/14),
goals/FIRE (4/14), walk-forward/optimisation (3/14), websockets (3/14), order book/market making
(3/14), risk limits (3/14), VaR/CVaR (3/14), rate limiting (3/14), tax (0/14 fetched),
time-weighted return (0/14), idempotency (0/14), two-phase/batch atomicity (0/14).

Those last four zeros are a useful finding: mechanisms that matter most for money safety are the
least advertised in READMEs. This build already implements idempotency, double-entry, hash-chain
audit, RBAC and TWR, and now adds the remaining common features (below).
