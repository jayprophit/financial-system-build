# Security model

The Financial System Build handles money movements and trading controls, so security is enforced in code and tested.

## Authentication and sessions

- Passwords: PBKDF2-HMAC-SHA256, 120,000 rounds, per-user 16-byte salt (`financial_system/auth.py`).
- Sessions: 256-bit random bearer tokens (`secrets.token_urlsafe(32)`), stored **only** as SHA-256 hashes, 12-hour expiry, revoked on logout or account disable.
- Login rate limit: 10 attempts / 5 minutes per IP; per-token API rate limit: 300 requests / minute.
- TOTP MFA (RFC 6238, SHA-1, 6 digits, 30 s, ±1 step window): optional self-service enrollment; when enabled, login requires `totp_code`.
- RBAC: `viewer < trader < admin`; every route enforces a minimum role; admins cannot disable or demote themselves.

## Authorisation of trading (the non-negotiable rule)

1. **AI proposes only** — `proposed_by: "ai"` orders must pass both the deterministic risk engine and the policy engine; an AI-proposed live order needs a human `approval_ref` and the actor must be an admin.
2. **AI cannot govern itself** — AI-originated limit changes are refused (403 `ai_cannot_change_limits`); only admins change limits; promotion stages are admin-only.
3. **LIVE is off by default** — enabling requires admin role, the exact phrase `ENABLE LIVE`, all seven global promotion gates complete, and no active emergency stop. Re-opening a gate automatically disables live mode.
4. **No live venue is connected** — the live path calls `NullExchangeAdapter`, which refuses everything with `live_not_connected`; no real trade can be placed by this build.

## Data integrity

- Double-entry ledger: balanced per currency, idempotent by reference, immutable; corrections by single linked reversal.
- Risk circuit breaker: drawdown from peak equity above `max_drawdown_pct` trips the breaker; buys are refused until an admin resets it (audited, critical alert).
- Trusted valuation: all prices/FX are from the deterministic simulated provider and labelled `simulated: true`.
- Audit trail: append-only, SHA-256 hash-chained (`prev_hash | ts | actor | action | canonical detail`); `GET /api/v1/audit/verify` reports the first tampered record.

## Web hardening

- Strict `Content-Security-Policy: default-src 'self'; script-src 'self'; ...` on all static files (no inline JS), plus `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`.
- JSON responses `Cache-Control: no-store`; request bodies capped at 512 KB; JSON parse errors → 400; unknown routes → 404.
- Static file serving is path-normalised and refuses traversal (`/static/../api.py` → 404).
- CSRF: API authentication uses `Authorization: Bearer` headers, not cookies, and mutating routes accept only JSON — browser form CSRF cannot authenticate. (If cookie sessions are added later, CSRF tokens are mandatory.)

## Data and SQL

- Every query uses parameterised SQL; no string interpolation of user values.
- Tokens, passwords, TOTP secrets and backup paths never appear in logs; request logging prints only method/path/status without query strings.

## Secrets and operations

- No secrets in the repository or image; `.env.example` contains only non-secret settings. Exchange keys are out of scope until a real adapter exists; the design requires no-withdrawal keys, IP allow-listing and rotation.
- Docker image runs as non-root (uid 10001), read-only root filesystem in compose, `no-new-privileges`, healthcheck.
- Backups and restores verify the copied SQLite image, financial schema for the recorded supported migration prefix, foreign keys and internal audit-chain continuity; SHA-256 describes the published image. Existing paths and SQLite sidecars are refused; a private staged image is installed via an atomic non-clobbering hard link. Audit-chain integrity is not external authenticity. Restore to a fresh offline path only (`financial_system/backup.py`).

## Known gaps (not claimed)

- No TLS termination in-process — run behind a TLS reverse proxy.
- No external secret manager, no dependency scanner (zero third-party runtime dependencies), no independent penetration test, no regulatory sign-off.
- TOTP secrets are stored in the database (protect the database file; use disk encryption / secrets manager in production).
- Live provider integration is not implemented.

### Order replay identity (offline qualification)

A client order identifier is a receipt lookup only for the same authenticated
actor and the same normalized symbol, side, quantity, order type, limit,
mode, proposer and approval reference. A conflicting request returns HTTP 409
without inserting a second order or replaying settlement. The in-process lock
covers the lookup/insert boundary; a unique-ID race from another connection is
reconciled only as an exact same-actor replay. Boolean quantities and oversized
approval references are rejected instead of silently coercing/truncating intent.

Regression tests exercise synthetic paper orders and a concurrent exact retry
against a disposable SQLite database; they verify one order and one journal
settlement. This is not production broker, regulatory, or live-execution
qualification. Live execution remains outside this change.

### Atomic paper risk and settlement (offline only)

For paper orders, the risk gate receives the same simulated price, rounded
minor-unit notional and fee later used by the immediate fill. Exposure checks
do not weaken the previous quote-based bound: they use the greater of the
simulated quote and settlement/limit price. Cash and reserve checks include the
fee and enforce the more conservative cash requirement. The candidate's own
proposed order row is not treated as an already occupied open-order slot;
other accepted/proposed orders still count. Sub-minor notionals, zero/net
fee-exhausted sells, out-of-range settlement values and sales above the
stored paper quantity are rejected before settlement. Zero gain/loss amounts
do not generate invalid zero-valued ledger postings.

Paper-order admission, risk and policy evidence, journal entry/postings,
position change, filled-order status and audit links are committed as one
SQLite transaction. Independent connections take the same SQLite write lock;
nested ledger and audit operations use savepoints rather than committing an
outer transaction. An unexpected failure rolls the entire paper operation back,
so a retry cannot inherit a newly stranded accepted row or partial settlement.
The hash-chain append itself also takes the database write lock when standalone.

These controls do not introduce a live exchange connection, alter live-mode
activation requirements or authorize execution. AI advisory previews still use
their existing quote-only preview; the paper order must pass the final risk
gate using actual simulated settlement terms. Resting paper limit orders are
recorded/cancellable but do not reserve funds or constitute a fill engine;
future execution would need a fresh admission/settlement protocol. Existing
historical incomplete orders are not deleted or auto-reconciled by this change.
The realised P&L daily-loss rule retains its existing accounting definition;
the fee-inclusive check here concerns paper cash and reserve.
