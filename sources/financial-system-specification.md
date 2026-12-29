# Genesis Financial Intelligence System — Financial System Build Specification

Status: derived engineering specification (2026-12-29). Source basis:
`sources/financial-intelligence-handoff.md` and `sources/financial-ai-system-build-conversation.md`
(Genesis project, conversation "Financial AI System Build"). Nothing in this document is evidence
that a capability exists; it states what the financial system must do.

## 1. Purpose and scope

The system is a unified financial operating layer inside Genesis covering cash, fiat and foreign
exchange, crypto assets, stocks, ETFs, funds, bonds and gilts, commodities, staking, yield, DeFi
positions and future instruments. It combines automated and manual trading, paper trading,
backtesting, portfolio management, AI-assisted research and risk-controlled execution.

The system must start small and scale without redesign: an example operating size is £1 per day
with a £9 reserve within a £40 budget, and all amounts, fees and limits must be configurable up to
£1 to £100,000+ by capital, fees, minimum order sizes and risk.

The system must never guarantee profit; every projection, backtest and yield figure must be
labelled as simulated or estimated.

The system shall separate concerns into cooperating engines: Capital, Portfolio, Trading, Yield,
Risk, AI Intelligence, Execution and Learning/Simulation.

## 2. Ledger and accounting

The ledger must be a double-entry, multi-currency ledger stored in a transactional database.

Every journal entry must contain at least two postings; the sum of debits must equal the sum of
credits for each currency; entries that do not balance must be rejected.

Every journal entry must carry an idempotency reference; replaying the same reference with the
same payload must return the original entry and never create a duplicate posting, and replaying the
same reference with a different payload must be rejected.

The ledger must support reversal entries that link to the reversed entry; an entry may be reversed
only once.

The chart of accounts must distinguish asset, liability, equity, income and expense account types.

The system must provide a trial balance report that proves total debits equal total credits.

The ledger must retain an append-only audit trail for every posting, order, limit change and mode
change; each audit record must include the hash of the previous record so that tampering is
detectable.

Posted ledger entries must never be deleted; corrections must be made through reversing entries.

## 3. Instruments, prices and FX

The system must maintain an instrument registry with symbol, asset class, quote currency and
owning engine.

The system must consume market data through a provider-neutral MarketDataAdapter interface; the
built-in simulation provider is sufficient for paper mode and must be labelled as simulated.

The portfolio must support valuation in a base currency using stored FX rates, and multi-currency
performance must be reported in native currency, BTC, GBP, USD and EUR.

The system must not hard-code historical rates, fees or yields as facts; provider facts must be
revalidated before use.

## 4. Risk and policy engines

A deterministic risk engine and a policy engine must gate every order and every mode change
between AI proposals and execution; the AI must never bypass the risk engine.

The AI must propose only. It must not submit unrestricted orders, must not modify its own live
risk limits, must not promote a strategy to live mode and must not access exchange credentials
directly.

The risk engine must enforce at minimum: maximum order notional, maximum position size per
instrument, maximum portfolio exposure per asset class, maximum daily loss, maximum drawdown,
maximum leverage (default off), minimum reserve, counterparty exposure limits and concentration
limits.

Risk limits must only be changed by an administrator, and every change must be written to the
audit trail with the previous and new value.

LIVE mode must be disabled by default; enabling live mode must require explicit administrator
confirmation, completed strategy promotion gates, and a recorded approval.

The emergency stop must halt all new orders immediately while preserving history, positions and
audit records; releasing the emergency stop must require an administrator action that is audited.

## 5. Trading, paper mode and promotion gates

A strategy must progress through promotion stages: research, backtest, walk-forward,
out-of-sample, paper, risk validation and explicit user approval before limited live trading is
permitted.

Paper orders must be evaluated by the risk engine and policy engine and, if accepted, filled
deterministically against the simulated price for the instrument.

Orders must be idempotent: a repeated client order id must return the existing order instead of
creating a second order.

Orders must support buy and sell sides, market and limit order types, and must record the
decision reason when rejected.

Live execution must use a provider-neutral ExchangeAdapter interface; exchange API keys must not
have withdrawal permissions, must be IP allow-listed, must be rotatable and must never be
committed to the repository or logs.

The system must not claim live trading works until a real adapter is connected and verified;
until then live orders must be rejected with an explicit not-connected or disabled reason.

## 6. Portfolio, yield and simulation

The portfolio engine must track positions, average cost, realised and unrealised profit and loss,
fees and FX impact.

The yield engine must provide a compound-interest projection supporting simple and compound
compounding, configurable compounding frequency, monthly contributions, fees and inflation
adjustment, and must present projections separately from guarantees.

The learning and simulation layer must provide backtesting with realistic fees, spread, slippage,
latency and partial fills, and must report metrics including total return, maximum drawdown,
win rate, profit factor, fees and slippage.

## 7. API, interfaces and dashboard

The system must expose a versioned REST API under /api/v1 with JSON payloads and OpenAPI-style
documentation.

The API must require authenticated sessions with role-based access control for viewer, trader
and administrator roles; unauthenticated requests must be rejected.

The API must validate and normalise all inputs, enforce per-session rate limits, avoid SQL
injection through parameterised queries and limit request body sizes.

The web dashboard must display account balances, trial balance, positions, orders, risk status,
mode and emergency-stop status, and must allow a trader to post a journal entry and place a
paper order through the API.

The user interface must indicate clearly when data is simulated, when live mode is disabled and
when the emergency stop is active.

## 8. Observability, testing and deployment

The system must provide health and readiness endpoints reporting mode, live status, emergency
stop status and database availability.

The system must log structured audit events for authentication, ledger, order, risk-limit and
system-mode actions.

The test suite must run without network access and without real trades; external providers must
be mocked or simulated in CI.

The system should be deployable as a self-contained service with a persistent database volume and
no secrets baked into images.

## 9. Compliance, governance and monetisation

The system must record consent, terms version, risk disclosures and data-retention policy before
enabling any regulated service.

The system must determine UK jurisdictional requirements before offering regulated services.

The system must not promise guaranteed returns in any tier; subscription tiers must be separated
from execution code and must enforce tenant isolation.

## 10. Data model

| Entity | Purpose |
| --- | --- |
| users | authenticated operators with role-based access |
| sessions | hashed bearer tokens with expiry |
| accounts | chart of accounts with type and currency |
| journal_entries | double-entry headers with idempotency reference |
| postings | debit and credit lines belonging to a journal entry |
| instruments | tradable symbols with asset class and engine |
| orders | risk-gated orders with mode, status and reason |
| risk_limits | deterministic numeric limits by global scope or symbol |
| positions | current holdings with average cost |
| fx_rates | stored exchange rates by pair |
| system_state | mode, live-enabled flag and emergency-stop state |
| audit_log | hash-chained audit trail |

## 11. Risks

- Risk: a risk-engine or policy bypass would allow unconstrained orders; the gate must be enforced server-side for every order path.
- Risk: loss of secrets or exchange credentials with withdrawal permissions would endanger funds.
- Risk: treating simulated prices or backtests as real performance would mislead users.

## 12. Constraints

- Constraint: no guaranteed returns may be shown or promised by the system or its marketing.
- Constraint: the first working slice must run offline with the Python standard library and SQLite.
- Constraint: live trading is disabled by default and must not be enabled without explicit owner approval.

## 13. Assumptions

- Assumption: the built-in simulated market data provider is acceptable for paper and backtest modes.
- Assumption: the operator starts with one base currency (GBP) and may extend to BTC, USD and EUR.

## 14. Open questions

- Open question: which first regulated provider (exchange or broker) should be integrated read-only for Stage 7?
- Open question: which jurisdiction-specific cost-basis method should be the default for UK users?

## 15. Decisions

- Decision: use SQLite with parameterised SQL for the first slice and keep the data model portable to PostgreSQL.
- Decision: implement the risk engine and policy engine as separate pure-Python modules with no external dependencies.
