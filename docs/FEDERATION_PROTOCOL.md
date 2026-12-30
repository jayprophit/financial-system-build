# Federation protocol (Agent Bridge Comm) — corrected reports

Authoritative parser: `queue_audit.py` in `jayprophit/agent-bridge-comm`.

## What a protocol-conforming report requires

An `eb-report` issue body MUST begin with a marker line, a single compact JSON
envelope line, a blank line, then the exact report body:

```
<!-- eb-report:gh-report-<24 hex> -->
{"message_id":"gh-report-<24 hex>","programme_id":"prg-93bbc3a82de3","protocol_version":"1.2.0-owner-context-build-order","cycle_id":"FH-002","report_sha256":"<64 hex>"}

<exact UTF-8 report body>
```

Rules enforced by the parser:

- labels: `engineering-bridge` **and** `eb-report` (never combined with `eb-review`).
- `report_sha256` = SHA-256 of the UTF-8 report body (everything after the blank line).
- `message_id` = `gh-report-` + first 24 hex characters of that digest.
- `programme_id` in the registered programme list (`prg-93bbc3a82de3`).
- `protocol_version` in the registered version list (`1.2.0-owner-context-build-order`).
- `cycle_id` matches `[A-Za-z0-9_-]{1,100}`; an optional HMAC `signature` is verified when present.
- Publisher must be authorised (`jayprophit`); no self-issued acknowledgement.

## History

| Record | Cycle | Status |
| --- | --- | --- |
| agent-bridge-comm issue **#70** (`FH-001-2026-12-30`) | FH-001 | Plain Markdown; manual receipt comment only; **not protocol-conforming**; preserved as provenance |
| agent-bridge-comm issue **#71** (`gh-report-18ec4a48655cc8ca2256d27c`) | FH-002 | Corrected: marker + envelope + body digest `18ec4a48655cc8ca2256d27c6a2928ff438d9dac74cb47bb8afd70a7ce0ff8ef`; formal review/ACK requested (outstanding) |

## Reproducible tooling

`scripts/agent_bridge_report.py` frames and validates reports exactly as the
parser does (`frame_report`, `parse_report`, `report_digest`, `report_id`).
Tests: `tests_app/test_ab_report.py` (roundtrip, tamper rejection, wrong
labels, review-marker rejection, frozen FH-002 digest constants).

```
python3 scripts/agent_bridge_report.py --body report.md --cycle FH-002 --out framed.md
```

Publication remains with the authorised owner publisher (the tool only frames
and validates; it never creates issues or self-issues acknowledgements).

## Reconciled baseline counts (as published in #71)

- Automated tests: **59 engine + 147 full-stack = 206** (before this tool's tests).
- Requirements: **217 registered**; **205 source-defined**; **6 proposed**
  supporting items (PROPOSED_IMPLEMENTATION, excluded from source coverage);
  legacy `FIN-0001…FIN-0005` preserved.
- Knowledge: **1,016** building blocks, **5,899** typed edges, verification PASS.
- OpenAPI 3.1: **136** paths.
- Weighted completion: **52.00%** (category scores, no inflation).
- Independent requirement acceptance: **0**.

## Decentralised standing requirement — recorded scope (not yet implemented)

- **Nostr**: event identity (pubkey + id + signature), signed financial
  notifications and authorised payment-request events; relay configuration by
  the owner; private records never published to public relays; relay content
  untrusted; reuse Agent Bridge Comm messaging where appropriate.
- **Blockchain**: read-only balances/history, local test-network adapters,
  provenance/audit-proof anchoring, digital asset accounting; no real transfers
  or deployments without separate authorisation; reuse 3D Blockchain
  infrastructure where suitable; no sensitive data on public ledgers.
- **Blockers unchanged**: PostgreSQL runtime, OCR, hosted browser qualification,
  tenancy/HSM, real-venue certification — all environment-blocked and documented.
