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
| REQ-000016 | Propose only | SRC-000003, SRC-000009 | BLK-000029 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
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
| REQ-000053 | Support market, limit, stop and stop-limit orders | SRC-000004 | BLK-000086 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000054 | Carry a positive stop trigger price and must rest in `accept | SRC-000004 | BLK-000087 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000055 | Support time-in-force values gtc, day, ioc and fok | SRC-000004 | BLK-000089 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000056 | Ioc and fok limit orders | SRC-000004 | BLK-000090 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000057 | Be cancelled with an explicit reason | SRC-000004 | BLK-000091 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000058 | Expire at the end of the trading day and expiry must be appl | SRC-000004 | BLK-000092 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000059 | Rest until the limit becomes | SRC-000004 | BLK-000093 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000060 | Marketable, and its trigger fire twice | SRC-000004 | BLK-000094 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000061 | Be evaluated at the stop trigger price | SRC-000004 | BLK-000095 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000062 | Expose a simulated order book | SRC-000004 | BLK-000097 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000063 | Support best bid/ask | SRC-000004 | BLK-000098 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000064 | Support mid price | SRC-000004 | BLK-000099 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000065 | Provide bond analytics: clean and dirty price, accrued inter | SRC-000004 | BLK-000100 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000066 | Provide European option analytics: Black-Scholes price, delt | SRC-000004 | BLK-000101 | Settings and configuration | — | — | MAPPED | UNVERIFIED |
| REQ-000067 | Provide portfolio risk analytics: a return correlation matri | SRC-000004 | BLK-000102 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000068 | Provide deterministic stress tests over named scenarios and  | SRC-000004 | BLK-000103 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000069 | Provide a FIRE / financial-independence projection from curr | SRC-000004 | BLK-000104 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000070 | Provide an instrument feature screener over the deterministi | SRC-000004 | BLK-000105 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000071 | Accessibility conformance for the interface | SRC-000004 | BLK-000106 | AI and machine learning, User interfaces | — | — | PROPOSED | UNVERIFIED |
| REQ-000072 | Let users create, list | SRC-000004 | BLK-000108 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000073 | Delete alert rules of kind price_above, price_below | SRC-000004 | BLK-000109 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000074 | Post dividend income to the double-entry ledger | SRC-000004 | BLK-000110 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000075 | Support an idempotent reference | SRC-000004 | BLK-000111 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000076 | Keep the trial balance balanced | SRC-000004 | BLK-000112 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000077 | Export CSV datasets for orders, positions, trial balance, eq | SRC-000004 | BLK-000113 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000078 | Keep a double-entry multi-currency ledger | SRC-000004 | BLK-000115 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000079 | Support immutable entries | SRC-000004 | BLK-000116 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000080 | Codex can work inside the local repository given to it; do n | SRC-000007 | BLK-000169 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000081 | Map the real Genesis structure and fit the financial system  | SRC-000007 | BLK-000170 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000082 | Must not directly control exchange credentials or submit unr | SRC-000007 | BLK-000171 | Security and cryptography, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000083 | Progress through backtesting, out-of-sample testing, paper t | SRC-000007 | BLK-000174 | API and integration layers, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000084 | Must not silently rewrite its own live risk limits or promot | SRC-000007 | BLK-000175 | API and integration layers, AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000085 | Be one source of requirements rather than copied literally | SRC-000007 | BLK-000176 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000086 | Extract requirements, remove duplicates/obsolete recommendat | SRC-000007 | BLK-000177 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000087 | Time-sensitive claims (fees, interest rates, platform availa | SRC-000007 | BLK-000178 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000088 | It is part of the larger Genesis ecosystem; an existing Gene | SRC-000007 | BLK-000181 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000089 | Remain configurable (no permanent assumption of £40) | SRC-000007 | BLK-000185 | Settings and configuration | — | — | MAPPED | UNVERIFIED |
| REQ-000090 | Must work with £1, £10, £20, £40, £100, £1,000, £100,000+ an | SRC-000007 | BLK-000186 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000091 | Must scale by capital, fees, minimum order sizes and risk co | SRC-000007 | BLK-000187 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000092 | Market Data → Feature Engineering → AI/Strategy Engine → Str | SRC-000007 | BLK-000200 | Communication protocols, AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000093 | NEVER be able to bypass the deterministic risk system | SRC-000007 | BLK-000201 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000094 | AI may recommend BUY/SELL/HOLD/REDUCE/INCREASE/REBALANCE/STA | SRC-000007 | BLK-000202 | AI and machine learning, Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000095 | Portfolio records for physical gold, silver, platinum, palla | SRC-000007 | BLK-000212 | Physical hardware | — | — | MAPPED | UNVERIFIED |
| REQ-000096 | Be clearly separated from guaranteed returns | SRC-000007 | BLK-000214 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000097 | Prepare for Free / Pro / Advanced / Business / Enterprise-AP | SRC-000007 | BLK-000238 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000098 | API versioning and contract tests | SRC-000007 | BLK-000239 | Networking, API and integration layers | — | — | PROPOSED | UNVERIFIED |
| REQ-000099 | Inspect Genesis, compare against the specification, identify | SRC-000007 | BLK-000266 | Data management, AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000100 | Backup and recovery | SRC-000007 | BLK-000267 | Data management, AI and machine learning | — | — | PROPOSED | UNVERIFIED |
| REQ-000101 | Continue from the handoff; when repository access is availab | SRC-000007 | BLK-000269 | Monitoring and observability | — | — | MAPPED | UNVERIFIED |
| REQ-000102 | Then build the implementation plan around what exists. | SRC-000007 | BLK-000270 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000103 | Do not create unnecessary duplicate services; do not delete  | SRC-000007 | BLK-000271 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000104 | No Genesis repo audit/matrix yet ( be first) | SRC-000008 | BLK-000336 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000105 | No provider facts verified (fees/APYs/availability historica | SRC-000008 | BLK-000345 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000106 | That a capability exists; it states what the financial syste | SRC-000009 | BLK-000366 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000107 | Start small and scale without redesign: an example operating | SRC-000009 | BLK-000369 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000108 | Be configurable up to | SRC-000009 | BLK-000370 | Settings and configuration | — | — | MAPPED | UNVERIFIED |
| REQ-000109 | Never guarantee profit | SRC-000009 | BLK-000371 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000110 | Every projection, backtest and yield figure be | SRC-000009 | BLK-000372 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000111 | Separate concerns into cooperating engines: Capital, Portfol | SRC-000009 | BLK-000373 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000112 | Be a double-entry, multi-currency ledger stored in a transac | SRC-000009 | BLK-000375 | Data management | — | — | MAPPED | UNVERIFIED |
| REQ-000113 | Contain at least two postings | SRC-000009 | BLK-000376 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000114 | Equal the sum of | SRC-000009 | BLK-000377 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000115 | Credits for each currency; entries that do not balance be re | SRC-000009 | BLK-000378 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000116 | Carry an idempotency reference | SRC-000009 | BLK-000379 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000117 | Replaying the same reference with the | SRC-000009 | BLK-000380 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000118 | Return the original entry and never create a duplicate posti | SRC-000009 | BLK-000381 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000119 | Same reference with a different payload be rejected | SRC-000009 | BLK-000382 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000120 | Support reversal entries that link to the reversed entry | SRC-000009 | BLK-000383 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000121 | An entry may be reversed | SRC-000009 | BLK-000384 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000122 | Distinguish asset, liability, equity, income and expense acc | SRC-000009 | BLK-000385 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000123 | Provide a trial balance report that proves total debits equa | SRC-000009 | BLK-000386 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000124 | Retain an append-only audit trail for every posting, order,  | SRC-000009 | BLK-000387 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000125 | Include the hash of the previous record so that tampering is | SRC-000009 | BLK-000388 | Security and cryptography, Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000126 | Never be deleted | SRC-000009 | BLK-000389 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000127 | Be made through reversing entries | SRC-000009 | BLK-000390 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000128 | Maintain an instrument registry | SRC-000009 | BLK-000392 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000129 | Support asset class | SRC-000009 | BLK-000393 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000130 | Support quote currency and | SRC-000009 | BLK-000394 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000131 | Consume market data through a provider-neutral MarketDataAda | SRC-000009 | BLK-000395 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000132 | The | SRC-000009 | BLK-000396 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000133 | Be labelled as simulated | SRC-000009 | BLK-000397 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000134 | Support valuation in a base currency using stored FX rates,  | SRC-000009 | BLK-000398 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000135 | Be reported in native currency, BTC, GBP, USD and EUR | SRC-000009 | BLK-000399 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000136 | Must not hard-code historical rates, fees or yields as facts | SRC-000009 | BLK-000400 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000137 | Provider facts be | SRC-000009 | BLK-000401 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000138 | Gate every order and every mode change | SRC-000009 | BLK-000403 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000139 | Never bypass the risk engine | SRC-000009 | BLK-000404 | AI and machine learning, Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000140 | Must not submit unrestricted orders, must not modify its own | SRC-000009 | BLK-000405 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000141 | Must not promote a strategy to live mode and must not access | SRC-000009 | BLK-000406 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000142 | Enforce at minimum: maximum order notional, maximum position | SRC-000009 | BLK-000407 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000143 | Only be changed by an administrator, and every change must b | SRC-000009 | BLK-000408 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000144 | Be disabled by default | SRC-000009 | BLK-000409 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000145 | Require explicit administrator | SRC-000009 | BLK-000410 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000146 | Halt all new orders immediately while preserving history, po | SRC-000009 | BLK-000411 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000147 | Require an administrator action that is audited | SRC-000009 | BLK-000412 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000148 | Progress through promotion stages: research, backtest, walk- | SRC-000009 | BLK-000414 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000149 | Be evaluated by the risk engine and policy engine and, if ac | SRC-000009 | BLK-000416 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000150 | Be idempotent: a repeated client order id must return the ex | SRC-000009 | BLK-000417 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000151 | Support buy and sell sides, market | SRC-000009 | BLK-000418 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000152 | Limit order types, and must record the | SRC-000009 | BLK-000419 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000153 | Use a provider-neutral ExchangeAdapter interface | SRC-000009 | BLK-000420 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000154 | Exchange API keys must not | SRC-000009 | BLK-000421 | Networking, Security and cryptography | — | — | MAPPED | UNVERIFIED |
| REQ-000155 | Be IP allow-listed, must be rotatable and must never be | SRC-000009 | BLK-000422 | Identity and access management | — | — | MAPPED | UNVERIFIED |
| REQ-000156 | Must not claim live trading works until a real adapter is co | SRC-000009 | BLK-000423 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000157 | Be rejected with an explicit not-connected or disabled reaso | SRC-000009 | BLK-000424 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000158 | Track positions, average cost, realised and unrealised profi | SRC-000009 | BLK-000426 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000159 | Provide a compound-interest projection supporting simple and | SRC-000009 | BLK-000427 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000160 | Present projections separately from guarantees | SRC-000009 | BLK-000428 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000161 | Provide backtesting | SRC-000009 | BLK-000429 | Testing and verification, Education and documentation | — | — | MAPPED | UNVERIFIED |
| REQ-000162 | Support realistic fees | SRC-000009 | BLK-000430 | Testing and verification, Education and documentation | — | — | MAPPED | UNVERIFIED |
| REQ-000163 | Report metrics including total return, maximum drawdown | SRC-000009 | BLK-000431 | Monitoring and observability, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000164 | Expose a versioned REST API under /api/v1 | SRC-000009 | BLK-000433 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000165 | Support JSON payloads | SRC-000009 | BLK-000434 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000166 | Require authenticated sessions | SRC-000009 | BLK-000435 | Networking, Identity and access management | — | — | MAPPED | UNVERIFIED |
| REQ-000167 | Session management and expiry | SRC-000009 | BLK-000436 | Networking, Identity and access management | — | — | PROPOSED | UNVERIFIED |
| REQ-000168 | Support role-based access control for viewer | SRC-000009 | BLK-000437 | Networking, Identity and access management | — | — | MAPPED | UNVERIFIED |
| REQ-000169 | And administrator roles; unauthenticated requests be rejecte | SRC-000009 | BLK-000438 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000170 | Validate and normalise all inputs, enforce per-session rate  | SRC-000009 | BLK-000439 | Networking, Identity and access management | — | — | MAPPED | UNVERIFIED |
| REQ-000171 | Display account balances, trial balance, positions, orders,  | SRC-000009 | BLK-000440 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000172 | Allow a trader to post a journal entry and place a | SRC-000009 | BLK-000441 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000173 | Indicate clearly when data is simulated, when live mode is d | SRC-000009 | BLK-000442 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000174 | Provide health and readiness endpoints reporting mode, live  | SRC-000009 | BLK-000445 | API and integration layers, Monitoring and observability | — | — | MAPPED | UNVERIFIED |
| REQ-000175 | Log structured audit events for authentication, ledger, orde | SRC-000009 | BLK-000446 | Identity and access management, Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000176 | Run without network access and without real trades | SRC-000009 | BLK-000447 | Networking, Monitoring and observability | — | — | MAPPED | UNVERIFIED |
| REQ-000177 | Be deployable as a self-contained service | SRC-000009 | BLK-000448 | Monitoring and observability, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000178 | Support a persistent database volume and | SRC-000009 | BLK-000449 | Data management, Monitoring and observability | — | — | MAPPED | UNVERIFIED |
| REQ-000179 | Record consent, terms version, risk disclosures and data-ret | SRC-000009 | BLK-000451 | Administration, Governance and compliance | — | — | MAPPED | UNVERIFIED |
| REQ-000180 | Determine UK jurisdictional requirements before offering reg | SRC-000009 | BLK-000452 | Administration, Governance and compliance | — | — | MAPPED | UNVERIFIED |
| REQ-000181 | Must not promise guaranteed returns in any tier | SRC-000009 | BLK-000453 | Administration, Governance and compliance | — | — | MAPPED | UNVERIFIED |
| REQ-000182 | Subscription tiers be separated | SRC-000009 | BLK-000454 | Administration, Governance and compliance | — | — | MAPPED | UNVERIFIED |
| REQ-000183 | Enforce tenant isolation | SRC-000009 | BLK-000455 | Administration, Governance and compliance | — | — | MAPPED | UNVERIFIED |
| REQ-000184 | Settle every paper trade on a T+0 basis | SRC-000012 | BLK-000498 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000185 | Record fees separately from principal | SRC-000012 | BLK-000499 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000186 | Approve before anything executes | SRC-000053 | BLK-000841 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000187 (FIN-0001) | Double-entry ledger | SRC-000055 | BLK-000868 | Applications | LedgerService.post_entry, LedgerService.reverse_entry, LedgerService.post_entry, LedgerService.reverse_entry | — | IMPLEMENTED | UNVERIFIED |
| REQ-000188 (FIN-0002) | Deterministic risk engine gates every order | SRC-000055 | BLK-000869 | Applications | RiskEngine.evaluate_order, RiskEngine.evaluate_order | — | IMPLEMENTED | UNVERIFIED |
| REQ-000189 (FIN-0003) | AI proposes only and cannot bypass policy | SRC-000055 | BLK-000870 | AI and machine learning, Administration | PolicyEngine.evaluate_order, PolicyEngine.evaluate_limit_change, PolicyEngine.evaluate_order, PolicyEngine.evaluate_limit_change | — | IMPLEMENTED | UNVERIFIED |
| REQ-000190 (FIN-0004) | Research to paper to live promotion gate | SRC-000055 | BLK-000871 | Applications | SystemService.enable_live_mode, SystemService.set_promotion_stage, SystemService.enable_live_mode, SystemService.set_promotion_stage | — | IMPLEMENTED | UNVERIFIED |
| REQ-000191 (FIN-0005) | Emergency stop preserves history | SRC-000055 | BLK-000872 | Administration | SystemService.set_emergency_stop, SystemService.set_emergency_stop | — | IMPLEMENTED | UNVERIFIED |
