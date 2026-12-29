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
| REQ-000015 | Be a cooperating engine alongside Capital, Portfolio, Tradin | SRC-000003 | BLK-000028 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000016 | Propose only | SRC-000003, SRC-000008 | BLK-000029 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000017 | Never place unrestricted orders, never modify its own live r | SRC-000003 | BLK-000030 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000018 | Be: observe → understand → simulate → learn → recommend → ri | SRC-000003 | BLK-000031 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000019 | Compute deterministic features from market data: momentum (1 | SRC-000003 | BLK-000033 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000020 | Never use future data | SRC-000003 | BLK-000034 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000021 | Use only candles with date at or before t | SRC-000003 | BLK-000035 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000022 | Classify regimes: trend (up/down/sideways), volatility (low/ | SRC-000003 | BLK-000036 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000023 | Label the price source as simulated unless a real provider i | SRC-000003 | BLK-000037 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000024 | Maintain a model registry | SRC-000003 | BLK-000039 | AI and machine learning, Education and documentation | — | — | MAPPED | UNVERIFIED |
| REQ-000025 | Support champion/challenger status | SRC-000003 | BLK-000040 | AI and machine learning, Monitoring and observability | — | — | MAPPED | UNVERIFIED |
| REQ-000026 | Support must record every training | SRC-000003 | BLK-000041 | AI and machine learning, Education and documentation | — | — | MAPPED | UNVERIFIED |
| REQ-000027 | Be reproducible from the stored seed, feature list and data  | SRC-000003 | BLK-000042 | Security and cryptography, AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000028 | Evaluate a challenger on a chronological validation split be | SRC-000003 | BLK-000043 | AI and machine learning, Education and documentation | — | — | MAPPED | UNVERIFIED |
| REQ-000029 | Must not promote itself and must record the previous champio | SRC-000003 | BLK-000044 | AI and machine learning, Education and documentation | — | — | MAPPED | UNVERIFIED |
| REQ-000030 | Express strategies as explicit, deterministic hypotheses (tr | SRC-000003 | BLK-000046 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000031 | Apply fees, spread and slippage and must execute at the next | SRC-000003 | BLK-000047 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000032 | Report bias guards, an out-of-sample split and, at minimum,  | SRC-000003 | BLK-000048 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000033 | Never claim live performance and must label every result as  | SRC-000003 | BLK-000049 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000034 | Provide historical VaR95, VaR99 and CVaR95 forecasts from th | SRC-000003 | BLK-000051 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000035 | State the method and its limitations | SRC-000003 | BLK-000052 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000036 | Propose allocations using inverse-volatility weights capped  | SRC-000003 | BLK-000053 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000037 | Must not place orders or change limits | SRC-000003 | BLK-000054 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000038 | Report realised and unrealised P&L attribution per symbol us | SRC-000003 | BLK-000055 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000039 | Carry a rationale, regime label, confidence score, citations | SRC-000003 | BLK-000057 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000040 | Remain `proposed` until a human trader or administrator appr | SRC-000003 | BLK-000058 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000041 | Submit the order as `proposed_by="ai"` with a human approval | SRC-000003 | BLK-000059 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000042 | Pass the deterministic risk engine and policy engine like an | SRC-000003 | BLK-000060 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000043 | Require an administrator actor and a recorded approval refer | SRC-000003 | BLK-000061 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000044 | Provide extractive retrieval over the documents derived from | SRC-000003 | BLK-000064 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000045 | State that no generative model is used | SRC-000003 | BLK-000065 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000046 | Be composed deterministically from features, regime rules, r | SRC-000003 | BLK-000066 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000047 | Never be presented as financial advice | SRC-000003 | BLK-000067 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000048 | Every AI action (experiment, backtest, proposal, approval, r | SRC-000003 | BLK-000069 | AI and machine learning, Monitoring and observability | — | — | MAPPED | UNVERIFIED |
| REQ-000049 | Be testable offline with simulated data and deterministic se | SRC-000003 | BLK-000070 | Storage and file systems, AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000050 | Offline change queue and replay | SRC-000003 | BLK-000071 | Storage and file systems, Middleware | — | — | PROPOSED | UNVERIFIED |
| REQ-000051 | Reconnect reconciliation after offline edits | SRC-000003 | BLK-000072 | Storage and file systems, AI and machine learning | — | — | PROPOSED | UNVERIFIED |
| REQ-000052 | No test may require a | SRC-000003 | BLK-000073 | AI and machine learning, Monitoring and observability | — | — | MAPPED | UNVERIFIED |
| REQ-000053 | Codex can work inside the local repository given to it; do n | SRC-000006 | BLK-000124 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000054 | Map the real Genesis structure and fit the financial system  | SRC-000006 | BLK-000125 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000055 | Must not directly control exchange credentials or submit unr | SRC-000006 | BLK-000126 | Security and cryptography, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000056 | Progress through backtesting, out-of-sample testing, paper t | SRC-000006 | BLK-000129 | API and integration layers, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000057 | Must not silently rewrite its own live risk limits or promot | SRC-000006 | BLK-000130 | API and integration layers, AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000058 | Be one source of requirements rather than copied literally | SRC-000006 | BLK-000131 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000059 | Extract requirements, remove duplicates/obsolete recommendat | SRC-000006 | BLK-000132 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000060 | Time-sensitive claims (fees, interest rates, platform availa | SRC-000006 | BLK-000133 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000061 | It is part of the larger Genesis ecosystem; an existing Gene | SRC-000006 | BLK-000136 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000062 | Remain configurable (no permanent assumption of £40) | SRC-000006 | BLK-000140 | Settings and configuration | — | — | MAPPED | UNVERIFIED |
| REQ-000063 | Must work with £1, £10, £20, £40, £100, £1,000, £100,000+ an | SRC-000006 | BLK-000141 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000064 | Must scale by capital, fees, minimum order sizes and risk co | SRC-000006 | BLK-000142 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000065 | Market Data → Feature Engineering → AI/Strategy Engine → Str | SRC-000006 | BLK-000155 | Communication protocols, AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000066 | NEVER be able to bypass the deterministic risk system | SRC-000006 | BLK-000156 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000067 | AI may recommend BUY/SELL/HOLD/REDUCE/INCREASE/REBALANCE/STA | SRC-000006 | BLK-000157 | AI and machine learning, Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000068 | Portfolio records for physical gold, silver, platinum, palla | SRC-000006 | BLK-000167 | Physical hardware | — | — | MAPPED | UNVERIFIED |
| REQ-000069 | Be clearly separated from guaranteed returns | SRC-000006 | BLK-000169 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000070 | Prepare for Free / Pro / Advanced / Business / Enterprise-AP | SRC-000006 | BLK-000193 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000071 | API versioning and contract tests | SRC-000006 | BLK-000194 | Networking, API and integration layers | — | — | PROPOSED | UNVERIFIED |
| REQ-000072 | Inspect Genesis, compare against the specification, identify | SRC-000006 | BLK-000221 | Data management, AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000073 | Backup and recovery | SRC-000006 | BLK-000222 | Data management, AI and machine learning | — | — | PROPOSED | UNVERIFIED |
| REQ-000074 | Continue from the handoff; when repository access is availab | SRC-000006 | BLK-000224 | Monitoring and observability | — | — | MAPPED | UNVERIFIED |
| REQ-000075 | Then build the implementation plan around what exists. | SRC-000006 | BLK-000225 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000076 | Do not create unnecessary duplicate services; do not delete  | SRC-000006 | BLK-000226 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000077 | No Genesis repo audit/matrix yet ( be first) | SRC-000007 | BLK-000291 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000078 | No provider facts verified (fees/APYs/availability historica | SRC-000007 | BLK-000300 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000079 | That a capability exists; it states what the financial syste | SRC-000008 | BLK-000321 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000080 | Start small and scale without redesign: an example operating | SRC-000008 | BLK-000324 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000081 | Be configurable up to | SRC-000008 | BLK-000325 | Settings and configuration | — | — | MAPPED | UNVERIFIED |
| REQ-000082 | Never guarantee profit | SRC-000008 | BLK-000326 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000083 | Every projection, backtest and yield figure be | SRC-000008 | BLK-000327 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000084 | Separate concerns into cooperating engines: Capital, Portfol | SRC-000008 | BLK-000328 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000085 | Be a double-entry, multi-currency ledger stored in a transac | SRC-000008 | BLK-000330 | Data management | — | — | MAPPED | UNVERIFIED |
| REQ-000086 | Contain at least two postings | SRC-000008 | BLK-000331 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000087 | Equal the sum of | SRC-000008 | BLK-000332 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000088 | Credits for each currency; entries that do not balance be re | SRC-000008 | BLK-000333 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000089 | Carry an idempotency reference | SRC-000008 | BLK-000334 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000090 | Replaying the same reference with the | SRC-000008 | BLK-000335 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000091 | Return the original entry and never create a duplicate posti | SRC-000008 | BLK-000336 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000092 | Same reference with a different payload be rejected | SRC-000008 | BLK-000337 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000093 | Support reversal entries that link to the reversed entry | SRC-000008 | BLK-000338 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000094 | An entry may be reversed | SRC-000008 | BLK-000339 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000095 | Distinguish asset, liability, equity, income and expense acc | SRC-000008 | BLK-000340 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000096 | Provide a trial balance report that proves total debits equa | SRC-000008 | BLK-000341 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000097 | Retain an append-only audit trail for every posting, order,  | SRC-000008 | BLK-000342 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000098 | Include the hash of the previous record so that tampering is | SRC-000008 | BLK-000343 | Security and cryptography, Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000099 | Never be deleted | SRC-000008 | BLK-000344 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000100 | Be made through reversing entries | SRC-000008 | BLK-000345 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000101 | Maintain an instrument registry | SRC-000008 | BLK-000347 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000102 | Support asset class | SRC-000008 | BLK-000348 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000103 | Support quote currency and | SRC-000008 | BLK-000349 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000104 | Consume market data through a provider-neutral MarketDataAda | SRC-000008 | BLK-000350 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000105 | The | SRC-000008 | BLK-000351 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000106 | Be labelled as simulated | SRC-000008 | BLK-000352 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000107 | Support valuation in a base currency using stored FX rates,  | SRC-000008 | BLK-000353 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000108 | Be reported in native currency, BTC, GBP, USD and EUR | SRC-000008 | BLK-000354 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000109 | Must not hard-code historical rates, fees or yields as facts | SRC-000008 | BLK-000355 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000110 | Provider facts be | SRC-000008 | BLK-000356 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000111 | Gate every order and every mode change | SRC-000008 | BLK-000358 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000112 | Never bypass the risk engine | SRC-000008 | BLK-000359 | AI and machine learning, Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000113 | Must not submit unrestricted orders, must not modify its own | SRC-000008 | BLK-000360 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000114 | Must not promote a strategy to live mode and must not access | SRC-000008 | BLK-000361 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000115 | Enforce at minimum: maximum order notional, maximum position | SRC-000008 | BLK-000362 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000116 | Only be changed by an administrator, and every change must b | SRC-000008 | BLK-000363 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000117 | Be disabled by default | SRC-000008 | BLK-000364 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000118 | Require explicit administrator | SRC-000008 | BLK-000365 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000119 | Halt all new orders immediately while preserving history, po | SRC-000008 | BLK-000366 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000120 | Require an administrator action that is audited | SRC-000008 | BLK-000367 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000121 | Progress through promotion stages: research, backtest, walk- | SRC-000008 | BLK-000369 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000122 | Be evaluated by the risk engine and policy engine and, if ac | SRC-000008 | BLK-000371 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000123 | Be idempotent: a repeated client order id must return the ex | SRC-000008 | BLK-000372 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000124 | Support buy and sell sides, market | SRC-000008 | BLK-000373 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000125 | Limit order types, and must record the | SRC-000008 | BLK-000374 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000126 | Use a provider-neutral ExchangeAdapter interface | SRC-000008 | BLK-000375 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000127 | Exchange API keys must not | SRC-000008 | BLK-000376 | Networking, Security and cryptography | — | — | MAPPED | UNVERIFIED |
| REQ-000128 | Be IP allow-listed, must be rotatable and must never be | SRC-000008 | BLK-000377 | Identity and access management | — | — | MAPPED | UNVERIFIED |
| REQ-000129 | Must not claim live trading works until a real adapter is co | SRC-000008 | BLK-000378 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000130 | Be rejected with an explicit not-connected or disabled reaso | SRC-000008 | BLK-000379 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000131 | Track positions, average cost, realised and unrealised profi | SRC-000008 | BLK-000381 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000132 | Provide a compound-interest projection supporting simple and | SRC-000008 | BLK-000382 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000133 | Present projections separately from guarantees | SRC-000008 | BLK-000383 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000134 | Provide backtesting | SRC-000008 | BLK-000384 | Testing and verification, Education and documentation | — | — | MAPPED | UNVERIFIED |
| REQ-000135 | Support realistic fees | SRC-000008 | BLK-000385 | Testing and verification, Education and documentation | — | — | MAPPED | UNVERIFIED |
| REQ-000136 | Report metrics including total return, maximum drawdown | SRC-000008 | BLK-000386 | Monitoring and observability, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000137 | Expose a versioned REST API under /api/v1 | SRC-000008 | BLK-000388 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000138 | Support JSON payloads | SRC-000008 | BLK-000389 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000139 | Require authenticated sessions | SRC-000008 | BLK-000390 | Networking, Identity and access management | — | — | MAPPED | UNVERIFIED |
| REQ-000140 | Session management and expiry | SRC-000008 | BLK-000391 | Networking, Identity and access management | — | — | PROPOSED | UNVERIFIED |
| REQ-000141 | Support role-based access control for viewer | SRC-000008 | BLK-000392 | Networking, Identity and access management | — | — | MAPPED | UNVERIFIED |
| REQ-000142 | And administrator roles; unauthenticated requests be rejecte | SRC-000008 | BLK-000393 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000143 | Validate and normalise all inputs, enforce per-session rate  | SRC-000008 | BLK-000394 | Networking, Identity and access management | — | — | MAPPED | UNVERIFIED |
| REQ-000144 | Display account balances, trial balance, positions, orders,  | SRC-000008 | BLK-000395 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000145 | Accessibility conformance for the interface | SRC-000008 | BLK-000396 | User interfaces, Monitoring and observability | — | — | PROPOSED | UNVERIFIED |
| REQ-000146 | Allow a trader to post a journal entry and place a | SRC-000008 | BLK-000397 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000147 | Indicate clearly when data is simulated, when live mode is d | SRC-000008 | BLK-000398 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000148 | Provide health and readiness endpoints reporting mode, live  | SRC-000008 | BLK-000401 | API and integration layers, Monitoring and observability | — | — | MAPPED | UNVERIFIED |
| REQ-000149 | Log structured audit events for authentication, ledger, orde | SRC-000008 | BLK-000402 | Identity and access management, Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000150 | Run without network access and without real trades | SRC-000008 | BLK-000403 | Networking, Monitoring and observability | — | — | MAPPED | UNVERIFIED |
| REQ-000151 | Be deployable as a self-contained service | SRC-000008 | BLK-000404 | Monitoring and observability, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000152 | Support a persistent database volume and | SRC-000008 | BLK-000405 | Data management, Monitoring and observability | — | — | MAPPED | UNVERIFIED |
| REQ-000153 | Record consent, terms version, risk disclosures and data-ret | SRC-000008 | BLK-000407 | Administration, Governance and compliance | — | — | MAPPED | UNVERIFIED |
| REQ-000154 | Determine UK jurisdictional requirements before offering reg | SRC-000008 | BLK-000408 | Administration, Governance and compliance | — | — | MAPPED | UNVERIFIED |
| REQ-000155 | Must not promise guaranteed returns in any tier | SRC-000008 | BLK-000409 | Administration, Governance and compliance | — | — | MAPPED | UNVERIFIED |
| REQ-000156 | Subscription tiers be separated | SRC-000008 | BLK-000410 | Administration, Governance and compliance | — | — | MAPPED | UNVERIFIED |
| REQ-000157 | Enforce tenant isolation | SRC-000008 | BLK-000411 | Administration, Governance and compliance | — | — | MAPPED | UNVERIFIED |
| REQ-000158 | Settle every paper trade on a T+0 basis | SRC-000011 | BLK-000454 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000159 | Record fees separately from principal | SRC-000011 | BLK-000455 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000160 | Approve before anything executes | SRC-000049 | BLK-000753 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000161 (FIN-0001) | Double-entry ledger | SRC-000051 | BLK-000769 | Applications | LedgerService.post_entry, LedgerService.reverse_entry, LedgerService.post_entry, LedgerService.reverse_entry | — | IMPLEMENTED | UNVERIFIED |
| REQ-000162 (FIN-0002) | Deterministic risk engine gates every order | SRC-000051 | BLK-000770 | Applications | RiskEngine.evaluate_order, RiskEngine.evaluate_order | — | IMPLEMENTED | UNVERIFIED |
| REQ-000163 (FIN-0003) | AI proposes only and cannot bypass policy | SRC-000051 | BLK-000771 | AI and machine learning, Administration | PolicyEngine.evaluate_order, PolicyEngine.evaluate_limit_change, PolicyEngine.evaluate_order, PolicyEngine.evaluate_limit_change | — | IMPLEMENTED | UNVERIFIED |
| REQ-000164 (FIN-0004) | Research to paper to live promotion gate | SRC-000051 | BLK-000772 | Applications | SystemService.enable_live_mode, SystemService.set_promotion_stage, SystemService.enable_live_mode, SystemService.set_promotion_stage | — | IMPLEMENTED | UNVERIFIED |
| REQ-000165 (FIN-0005) | Emergency stop preserves history | SRC-000051 | BLK-000773 | Administration | SystemService.set_emergency_stop, SystemService.set_emergency_stop | — | IMPLEMENTED | UNVERIFIED |
