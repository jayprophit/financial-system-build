# Requirements audit (WP-AUDIT-01)

Generated deterministically by `scripts/requirements_audit.py` from the
`ekae` knowledge store (`registries/requirements.json`). Classification is
NOT implementation coverage or independent acceptance.

## Classification (mutually exclusive partition)

| Classification | Count | Rule |
| --- | --- | --- |
| source_defined | 205 | evidence_class == USER_DEFINED_REQUIREMENT and not proposed |
| proposed | 6 | proposed is true (PROPOSED_IMPLEMENTATION supporting requirement) |
| documented_fact | 6 | any other evidence_class |
| **total** | **217** | |

## Legacy identifiers

Expected: FIN-0001, FIN-0002, FIN-0003, FIN-0004, FIN-0005; preserved: FIN-0001, FIN-0002, FIN-0003, FIN-0004, FIN-0005 (all preserved: True).

## Gaps (of 217 registered records)

- without linked implementation symbols: 212
- without linked executed tests: 217
- not independently accepted: 217

## documented_fact records (extraction noise, flagged not removed)

- `REQ-000107` — Codex can work inside the local repository given to it; do not initially tell it to rewrite everything — give it the Genesis root, let it inspect first, require a branch + staged implementation.
- `REQ-000119` — Market Data → Feature Engineering → AI/Strategy Engine → Strategy Proposal → **Deterministic Risk Engine** → Policy Engine → Execution Engine → Exchange/Broker/Protocol Adapter → External provider.
- `REQ-000121` — AI may recommend BUY/SELL/HOLD/REDUCE/INCREASE/REBALANCE/STAKE/UNSTAKE etc.; the risk/policy layer decides whether permitted.
- `REQ-000127` — Continue from the handoff; when repository access is available, inspect the ACTUAL Genesis repo before proposing major changes; produce a repository-specific matrix: Requirement | Existing Genesis component | Status | Reuse | Modify | New c
- `REQ-000128` — Then build the implementation plan around what exists.
- `REQ-000129` — Do not create unnecessary duplicate services; do not delete existing functionality simply because another architecture would be cleaner; improve Genesis incrementally.

## proposed records

- `REQ-000050` — Proposed supporting requirement for REQ-000049: Offline change queue and replay. Not approved; requires validation.
- `REQ-000051` — Proposed supporting requirement for REQ-000049: Reconnect reconciliation after offline edits. Not approved; requires validation.
- `REQ-000071` — Proposed supporting requirement for REQ-000070: Accessibility conformance for the interface. Not approved; requires validation.
- `REQ-000098` — Proposed supporting requirement for REQ-000097: API versioning and contract tests. Not approved; requires validation.
- `REQ-000126` — Proposed supporting requirement for REQ-000125: Backup and recovery. Not approved; requires validation.
- `REQ-000193` — Proposed supporting requirement for REQ-000192: Session management and expiry. Not approved; requires validation.
