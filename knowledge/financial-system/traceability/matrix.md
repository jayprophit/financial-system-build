# Requirements Traceability Matrix

| Requirement | Name | Source | Block | Layers | Implementation | Tests | Lifecycle | Verification |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| REQ-000001 | Reconcile the internal ledger against the broker statement e | SRC-000001 | BLK-000002 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000002 | Flag any account whose balance differs from the broker state | SRC-000001 | BLK-000003 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000003 | This document records the accounting rules the financial sys | SRC-000002 | BLK-000005 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000004 | Keep a chart of accounts | SRC-000002 | BLK-000007 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000005 | Support types asset | SRC-000002 | BLK-000008 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000006 | Be recorded as an asset account | SRC-000002 | BLK-000009 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000007 | Be recorded as a | SRC-000002 | BLK-000010 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000008 | Be recorded as an income account and fees as an | SRC-000002 | BLK-000011 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000009 | Have balanced debits and credits per currency | SRC-000002 | BLK-000013 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000010 | Must be rejected. | SRC-000002 | BLK-000014 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000011 | Be edited | SRC-000002 | BLK-000015 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000012 | Be reversed with a linked reversal | SRC-000002 | BLK-000016 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000013 | Prevent duplicate postings | SRC-000002 | BLK-000017 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000014 | Provide a trial balance and must flag any account whose bala | SRC-000002 | BLK-000019 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000015 | Codex can work inside the local repository given to it; do n | SRC-000005 | BLK-000066 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000016 | Map the real Genesis structure and fit the financial system  | SRC-000005 | BLK-000067 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000017 | Must not directly control exchange credentials or submit unr | SRC-000005 | BLK-000068 | Security and cryptography, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000018 | Progress through backtesting, out-of-sample testing, paper t | SRC-000005 | BLK-000071 | API and integration layers, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000019 | Must not silently rewrite its own live risk limits or promot | SRC-000005 | BLK-000072 | API and integration layers, AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000020 | Be one source of requirements rather than copied literally | SRC-000005 | BLK-000073 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000021 | Extract requirements, remove duplicates/obsolete recommendat | SRC-000005 | BLK-000074 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000022 | Time-sensitive claims (fees, interest rates, platform availa | SRC-000005 | BLK-000075 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000023 | It is part of the larger Genesis ecosystem; an existing Gene | SRC-000005 | BLK-000078 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000024 | Remain configurable (no permanent assumption of £40) | SRC-000005 | BLK-000082 | Settings and configuration | — | — | MAPPED | UNVERIFIED |
| REQ-000025 | Must work with £1, £10, £20, £40, £100, £1,000, £100,000+ an | SRC-000005 | BLK-000083 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000026 | Must scale by capital, fees, minimum order sizes and risk co | SRC-000005 | BLK-000084 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000027 | Market Data → Feature Engineering → AI/Strategy Engine → Str | SRC-000005 | BLK-000097 | Communication protocols, AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000028 | NEVER be able to bypass the deterministic risk system | SRC-000005 | BLK-000098 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000029 | AI may recommend BUY/SELL/HOLD/REDUCE/INCREASE/REBALANCE/STA | SRC-000005 | BLK-000099 | AI and machine learning, Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000030 | Portfolio records for physical gold, silver, platinum, palla | SRC-000005 | BLK-000109 | Physical hardware | — | — | MAPPED | UNVERIFIED |
| REQ-000031 | Be clearly separated from guaranteed returns | SRC-000005 | BLK-000111 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000032 | Prepare for Free / Pro / Advanced / Business / Enterprise-AP | SRC-000005 | BLK-000135 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000033 | API versioning and contract tests | SRC-000005 | BLK-000136 | Networking, API and integration layers | — | — | PROPOSED | UNVERIFIED |
| REQ-000034 | Inspect Genesis, compare against the specification, identify | SRC-000005 | BLK-000163 | Data management, AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000035 | Backup and recovery | SRC-000005 | BLK-000164 | Data management, AI and machine learning | — | — | PROPOSED | UNVERIFIED |
| REQ-000036 | Continue from the handoff; when repository access is availab | SRC-000005 | BLK-000166 | Monitoring and observability | — | — | MAPPED | UNVERIFIED |
| REQ-000037 | Then build the implementation plan around what exists. | SRC-000005 | BLK-000167 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000038 | Do not create unnecessary duplicate services; do not delete  | SRC-000005 | BLK-000168 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000039 | No Genesis repo audit/matrix yet ( be first) | SRC-000006 | BLK-000233 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000040 | No provider facts verified (fees/APYs/availability historica | SRC-000006 | BLK-000242 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000041 | That a capability exists; it states what the financial syste | SRC-000007 | BLK-000263 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000042 | Start small and scale without redesign: an example operating | SRC-000007 | BLK-000266 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000043 | Be configurable up to | SRC-000007 | BLK-000267 | Settings and configuration | — | — | MAPPED | UNVERIFIED |
| REQ-000044 | Never guarantee profit | SRC-000007 | BLK-000268 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000045 | Every projection, backtest and yield figure be | SRC-000007 | BLK-000269 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000046 | Separate concerns into cooperating engines: Capital, Portfol | SRC-000007 | BLK-000270 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000047 | Be a double-entry, multi-currency ledger stored in a transac | SRC-000007 | BLK-000272 | Data management | — | — | MAPPED | UNVERIFIED |
| REQ-000048 | Contain at least two postings | SRC-000007 | BLK-000273 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000049 | Equal the sum of | SRC-000007 | BLK-000274 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000050 | Credits for each currency; entries that do not balance be re | SRC-000007 | BLK-000275 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000051 | Carry an idempotency reference | SRC-000007 | BLK-000276 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000052 | Replaying the same reference with the | SRC-000007 | BLK-000277 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000053 | Return the original entry and never create a duplicate posti | SRC-000007 | BLK-000278 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000054 | Same reference with a different payload be rejected | SRC-000007 | BLK-000279 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000055 | Support reversal entries that link to the reversed entry | SRC-000007 | BLK-000280 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000056 | An entry may be reversed | SRC-000007 | BLK-000281 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000057 | Distinguish asset, liability, equity, income and expense acc | SRC-000007 | BLK-000282 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000058 | Provide a trial balance report that proves total debits equa | SRC-000007 | BLK-000283 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000059 | Retain an append-only audit trail for every posting, order,  | SRC-000007 | BLK-000284 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000060 | Include the hash of the previous record so that tampering is | SRC-000007 | BLK-000285 | Security and cryptography, Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000061 | Never be deleted | SRC-000007 | BLK-000286 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000062 | Be made through reversing entries | SRC-000007 | BLK-000287 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000063 | Maintain an instrument registry | SRC-000007 | BLK-000289 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000064 | Support asset class | SRC-000007 | BLK-000290 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000065 | Support quote currency and | SRC-000007 | BLK-000291 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000066 | Consume market data through a provider-neutral MarketDataAda | SRC-000007 | BLK-000292 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000067 | The | SRC-000007 | BLK-000293 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000068 | Be labelled as simulated | SRC-000007 | BLK-000294 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000069 | Support valuation in a base currency using stored FX rates,  | SRC-000007 | BLK-000295 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000070 | Be reported in native currency, BTC, GBP, USD and EUR | SRC-000007 | BLK-000296 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000071 | Must not hard-code historical rates, fees or yields as facts | SRC-000007 | BLK-000297 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000072 | Provider facts be | SRC-000007 | BLK-000298 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000073 | Gate every order and every mode change | SRC-000007 | BLK-000300 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000074 | Never bypass the risk engine | SRC-000007 | BLK-000301 | AI and machine learning, Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000075 | Propose only | SRC-000007 | BLK-000302 | AI and machine learning, Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000076 | Must not submit unrestricted orders, must not modify its own | SRC-000007 | BLK-000303 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000077 | Must not promote a strategy to live mode and must not access | SRC-000007 | BLK-000304 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000078 | Enforce at minimum: maximum order notional, maximum position | SRC-000007 | BLK-000305 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000079 | Only be changed by an administrator, and every change must b | SRC-000007 | BLK-000306 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000080 | Be disabled by default | SRC-000007 | BLK-000307 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000081 | Require explicit administrator | SRC-000007 | BLK-000308 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000082 | Halt all new orders immediately while preserving history, po | SRC-000007 | BLK-000309 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000083 | Require an administrator action that is audited | SRC-000007 | BLK-000310 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000084 | Progress through promotion stages: research, backtest, walk- | SRC-000007 | BLK-000312 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000085 | Be evaluated by the risk engine and policy engine and, if ac | SRC-000007 | BLK-000314 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000086 | Be idempotent: a repeated client order id must return the ex | SRC-000007 | BLK-000315 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000087 | Support buy and sell sides, market | SRC-000007 | BLK-000316 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000088 | Limit order types, and must record the | SRC-000007 | BLK-000317 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000089 | Use a provider-neutral ExchangeAdapter interface | SRC-000007 | BLK-000318 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000090 | Exchange API keys must not | SRC-000007 | BLK-000319 | Networking, Security and cryptography | — | — | MAPPED | UNVERIFIED |
| REQ-000091 | Be IP allow-listed, must be rotatable and must never be | SRC-000007 | BLK-000320 | Identity and access management | — | — | MAPPED | UNVERIFIED |
| REQ-000092 | Must not claim live trading works until a real adapter is co | SRC-000007 | BLK-000321 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000093 | Be rejected with an explicit not-connected or disabled reaso | SRC-000007 | BLK-000322 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000094 | Track positions, average cost, realised and unrealised profi | SRC-000007 | BLK-000324 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000095 | Provide a compound-interest projection supporting simple and | SRC-000007 | BLK-000325 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000096 | Present projections separately from guarantees | SRC-000007 | BLK-000326 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000097 | Provide backtesting | SRC-000007 | BLK-000327 | Testing and verification, Education and documentation | — | — | MAPPED | UNVERIFIED |
| REQ-000098 | Support realistic fees | SRC-000007 | BLK-000328 | Testing and verification, Education and documentation | — | — | MAPPED | UNVERIFIED |
| REQ-000099 | Report metrics including total return, maximum drawdown | SRC-000007 | BLK-000329 | Monitoring and observability, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000100 | Expose a versioned REST API under /api/v1 | SRC-000007 | BLK-000331 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000101 | Support JSON payloads | SRC-000007 | BLK-000332 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000102 | Require authenticated sessions | SRC-000007 | BLK-000333 | Networking, Identity and access management | — | — | MAPPED | UNVERIFIED |
| REQ-000103 | Session management and expiry | SRC-000007 | BLK-000334 | Networking, Identity and access management | — | — | PROPOSED | UNVERIFIED |
| REQ-000104 | Support role-based access control for viewer | SRC-000007 | BLK-000335 | Networking, Identity and access management | — | — | MAPPED | UNVERIFIED |
| REQ-000105 | And administrator roles; unauthenticated requests be rejecte | SRC-000007 | BLK-000336 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000106 | Validate and normalise all inputs, enforce per-session rate  | SRC-000007 | BLK-000337 | Networking, Identity and access management | — | — | MAPPED | UNVERIFIED |
| REQ-000107 | Display account balances, trial balance, positions, orders,  | SRC-000007 | BLK-000338 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000108 | Accessibility conformance for the interface | SRC-000007 | BLK-000339 | User interfaces, Monitoring and observability | — | — | PROPOSED | UNVERIFIED |
| REQ-000109 | Allow a trader to post a journal entry and place a | SRC-000007 | BLK-000340 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000110 | Indicate clearly when data is simulated, when live mode is d | SRC-000007 | BLK-000341 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000111 | Provide health and readiness endpoints reporting mode, live  | SRC-000007 | BLK-000344 | API and integration layers, Monitoring and observability | — | — | MAPPED | UNVERIFIED |
| REQ-000112 | Log structured audit events for authentication, ledger, orde | SRC-000007 | BLK-000345 | Identity and access management, Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000113 | Run without network access and without real trades | SRC-000007 | BLK-000346 | Networking, Monitoring and observability | — | — | MAPPED | UNVERIFIED |
| REQ-000114 | Be deployable as a self-contained service | SRC-000007 | BLK-000347 | Monitoring and observability, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000115 | Support a persistent database volume and | SRC-000007 | BLK-000348 | Data management, Monitoring and observability | — | — | MAPPED | UNVERIFIED |
| REQ-000116 | Record consent, terms version, risk disclosures and data-ret | SRC-000007 | BLK-000350 | Administration, Governance and compliance | — | — | MAPPED | UNVERIFIED |
| REQ-000117 | Determine UK jurisdictional requirements before offering reg | SRC-000007 | BLK-000351 | Administration, Governance and compliance | — | — | MAPPED | UNVERIFIED |
| REQ-000118 | Must not promise guaranteed returns in any tier | SRC-000007 | BLK-000352 | Administration, Governance and compliance | — | — | MAPPED | UNVERIFIED |
| REQ-000119 | Subscription tiers be separated | SRC-000007 | BLK-000353 | Administration, Governance and compliance | — | — | MAPPED | UNVERIFIED |
| REQ-000120 | Enforce tenant isolation | SRC-000007 | BLK-000354 | Administration, Governance and compliance | — | — | MAPPED | UNVERIFIED |
| REQ-000121 | Settle every paper trade on a T+0 basis | SRC-000010 | BLK-000397 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000122 | Record fees separately from principal | SRC-000010 | BLK-000398 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000123 (FIN-0001) | Double-entry ledger | SRC-000037 | BLK-000580 | Applications | LedgerService.post_entry, LedgerService.reverse_entry, LedgerService.post_entry, LedgerService.reverse_entry | — | IMPLEMENTED | UNVERIFIED |
| REQ-000124 (FIN-0002) | Deterministic risk engine gates every order | SRC-000037 | BLK-000581 | Applications | RiskEngine.evaluate_order, RiskEngine.evaluate_order | — | IMPLEMENTED | UNVERIFIED |
| REQ-000125 (FIN-0003) | AI proposes only and cannot bypass policy | SRC-000037 | BLK-000582 | AI and machine learning, Administration | PolicyEngine.evaluate_order, PolicyEngine.evaluate_limit_change, PolicyEngine.evaluate_order, PolicyEngine.evaluate_limit_change | — | IMPLEMENTED | UNVERIFIED |
| REQ-000126 (FIN-0004) | Research to paper to live promotion gate | SRC-000037 | BLK-000583 | Applications | SystemService.enable_live_mode, SystemService.set_promotion_stage, SystemService.enable_live_mode, SystemService.set_promotion_stage | — | IMPLEMENTED | UNVERIFIED |
| REQ-000127 (FIN-0005) | Emergency stop preserves history | SRC-000037 | BLK-000584 | Administration | SystemService.set_emergency_stop, SystemService.set_emergency_stop | — | IMPLEMENTED | UNVERIFIED |
