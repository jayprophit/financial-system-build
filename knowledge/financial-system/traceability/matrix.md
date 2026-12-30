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
| REQ-000016 | Propose only | SRC-000003, SRC-000010 | BLK-000029 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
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
| REQ-000080 | Support trailing-stop orders that ratchet an extreme price a | SRC-000005 | BLK-000129 | Settings and configuration, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000081 | Support cancel/replace (order modification) for open untrigg | SRC-000005 | BLK-000130 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000082 | Provide walk-forward optimisation with parameters chosen onl | SRC-000005 | BLK-000131 | AI and machine learning, Settings and configuration | — | — | MAPPED | UNVERIFIED |
| REQ-000083 | Provide inverse-volatility, minimum-variance, maximum-Sharpe | SRC-000005 | BLK-000132 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000084 | Support two-phase pending entries | SRC-000005 | BLK-000133 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000085 | Support excluded from balances until committed | SRC-000005 | BLK-000134 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000086 | Support atomic linked transfer chains | SRC-000005 | BLK-000135 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000087 | Export and import a plain-text ledger format and query entri | SRC-000005 | BLK-000136 | Monitoring and observability, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000088 | Support deterministic ledger rules that tag entries automati | SRC-000005 | BLK-000137 | Automation, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000089 | Produce a UK-style CGT report using same-day, 30-day and Sec | SRC-000005 | BLK-000138 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000090 | Produce a PDF tear sheet without external libraries | SRC-000005 | BLK-000139 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000091 | Import CSV, OFX and QIF statements | SRC-000005 | BLK-000140 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000092 | OCR of scanned statements is not supported offline | SRC-000005 | BLK-000141 | Storage and file systems, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000093 | Deliver signed webhooks | SRC-000005 | BLK-000142 | API and integration layers, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000094 | Support optional SMTP/Telegram channels | SRC-000005 | BLK-000143 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000095 | Support switching the market data provider to a public HTTP  | SRC-000005 | BLK-000144 | Networking, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000096 | Expose signed exchange adapter routing for live mode | SRC-000005 | BLK-000145 | Networking, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000097 | Stream events over a minimal WebSocket endpoint | SRC-000005 | BLK-000146 | Communication protocols, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000098 | API versioning and contract tests | SRC-000005 | BLK-000147 | Networking, Communication protocols | — | — | PROPOSED | UNVERIFIED |
| REQ-000099 | Expose Prometheus metrics | SRC-000005 | BLK-000148 | Monitoring and observability, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000100 | Provide a provider key vault with rotation using env master  | SRC-000005 | BLK-000149 | Security and cryptography, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000101 | Provide read-only Ethereum RPC balance checks, FIX message b | SRC-000005 | BLK-000150 | Middleware, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000102 | Provide option chains | SRC-000005 | BLK-000151 | Settings and configuration, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000103 | Support American binomial pricing | SRC-000005 | BLK-000152 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000104 | Support yield-curve bootstrapping | SRC-000005 | BLK-000153 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000105 | Support Monte-Carlo FIRE | SRC-000005 | BLK-000154 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000106 | Support anomaly scoring | SRC-000005 | BLK-000155 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000107 | Codex can work inside the local repository given to it; do n | SRC-000008 | BLK-000199 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000108 | Map the real Genesis structure and fit the financial system  | SRC-000008 | BLK-000200 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000109 | Must not directly control exchange credentials or submit unr | SRC-000008 | BLK-000201 | Security and cryptography, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000110 | Progress through backtesting, out-of-sample testing, paper t | SRC-000008 | BLK-000204 | API and integration layers, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000111 | Must not silently rewrite its own live risk limits or promot | SRC-000008 | BLK-000205 | API and integration layers, AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000112 | Be one source of requirements rather than copied literally | SRC-000008 | BLK-000206 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000113 | Extract requirements, remove duplicates/obsolete recommendat | SRC-000008 | BLK-000207 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000114 | Time-sensitive claims (fees, interest rates, platform availa | SRC-000008 | BLK-000208 | API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000115 | It is part of the larger Genesis ecosystem; an existing Gene | SRC-000008 | BLK-000211 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000116 | Remain configurable (no permanent assumption of £40) | SRC-000008 | BLK-000215 | Settings and configuration | — | — | MAPPED | UNVERIFIED |
| REQ-000117 | Must work with £1, £10, £20, £40, £100, £1,000, £100,000+ an | SRC-000008 | BLK-000216 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000118 | Must scale by capital, fees, minimum order sizes and risk co | SRC-000008 | BLK-000217 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000119 | Market Data → Feature Engineering → AI/Strategy Engine → Str | SRC-000008 | BLK-000230 | Communication protocols, AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000120 | NEVER be able to bypass the deterministic risk system | SRC-000008 | BLK-000231 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000121 | AI may recommend BUY/SELL/HOLD/REDUCE/INCREASE/REBALANCE/STA | SRC-000008 | BLK-000232 | AI and machine learning, Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000122 | Portfolio records for physical gold, silver, platinum, palla | SRC-000008 | BLK-000242 | Physical hardware | — | — | MAPPED | UNVERIFIED |
| REQ-000123 | Be clearly separated from guaranteed returns | SRC-000008 | BLK-000244 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000124 | Prepare for Free / Pro / Advanced / Business / Enterprise-AP | SRC-000008 | BLK-000268 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000125 | Inspect Genesis, compare against the specification, identify | SRC-000008 | BLK-000295 | Data management, AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000126 | Backup and recovery | SRC-000008 | BLK-000296 | Data management, AI and machine learning | — | — | PROPOSED | UNVERIFIED |
| REQ-000127 | Continue from the handoff; when repository access is availab | SRC-000008 | BLK-000298 | Monitoring and observability | — | — | MAPPED | UNVERIFIED |
| REQ-000128 | Then build the implementation plan around what exists. | SRC-000008 | BLK-000299 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000129 | Do not create unnecessary duplicate services; do not delete  | SRC-000008 | BLK-000300 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000130 | No Genesis repo audit/matrix yet ( be first) | SRC-000009 | BLK-000365 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000131 | No provider facts verified (fees/APYs/availability historica | SRC-000009 | BLK-000374 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000132 | That a capability exists; it states what the financial syste | SRC-000010 | BLK-000395 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000133 | Start small and scale without redesign: an example operating | SRC-000010 | BLK-000398 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000134 | Be configurable up to | SRC-000010 | BLK-000399 | Settings and configuration | — | — | MAPPED | UNVERIFIED |
| REQ-000135 | Never guarantee profit | SRC-000010 | BLK-000400 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000136 | Every projection, backtest and yield figure be | SRC-000010 | BLK-000401 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000137 | Separate concerns into cooperating engines: Capital, Portfol | SRC-000010 | BLK-000402 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000138 | Be a double-entry, multi-currency ledger stored in a transac | SRC-000010 | BLK-000404 | Data management | — | — | MAPPED | UNVERIFIED |
| REQ-000139 | Contain at least two postings | SRC-000010 | BLK-000405 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000140 | Equal the sum of | SRC-000010 | BLK-000406 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000141 | Credits for each currency; entries that do not balance be re | SRC-000010 | BLK-000407 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000142 | Carry an idempotency reference | SRC-000010 | BLK-000408 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000143 | Replaying the same reference with the | SRC-000010 | BLK-000409 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000144 | Return the original entry and never create a duplicate posti | SRC-000010 | BLK-000410 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000145 | Same reference with a different payload be rejected | SRC-000010 | BLK-000411 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000146 | Support reversal entries that link to the reversed entry | SRC-000010 | BLK-000412 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000147 | An entry may be reversed | SRC-000010 | BLK-000413 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000148 | Distinguish asset, liability, equity, income and expense acc | SRC-000010 | BLK-000414 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000149 | Provide a trial balance report that proves total debits equa | SRC-000010 | BLK-000415 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000150 | Retain an append-only audit trail for every posting, order,  | SRC-000010 | BLK-000416 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000151 | Include the hash of the previous record so that tampering is | SRC-000010 | BLK-000417 | Security and cryptography, Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000152 | Never be deleted | SRC-000010 | BLK-000418 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000153 | Be made through reversing entries | SRC-000010 | BLK-000419 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000154 | Maintain an instrument registry | SRC-000010 | BLK-000421 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000155 | Support asset class | SRC-000010 | BLK-000422 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000156 | Support quote currency and | SRC-000010 | BLK-000423 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000157 | Consume market data through a provider-neutral MarketDataAda | SRC-000010 | BLK-000424 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000158 | The | SRC-000010 | BLK-000425 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000159 | Be labelled as simulated | SRC-000010 | BLK-000426 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000160 | Support valuation in a base currency using stored FX rates,  | SRC-000010 | BLK-000427 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000161 | Be reported in native currency, BTC, GBP, USD and EUR | SRC-000010 | BLK-000428 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000162 | Must not hard-code historical rates, fees or yields as facts | SRC-000010 | BLK-000429 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000163 | Provider facts be | SRC-000010 | BLK-000430 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000164 | Gate every order and every mode change | SRC-000010 | BLK-000432 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000165 | Never bypass the risk engine | SRC-000010 | BLK-000433 | AI and machine learning, Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000166 | Must not submit unrestricted orders, must not modify its own | SRC-000010 | BLK-000434 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000167 | Must not promote a strategy to live mode and must not access | SRC-000010 | BLK-000435 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000168 | Enforce at minimum: maximum order notional, maximum position | SRC-000010 | BLK-000436 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000169 | Only be changed by an administrator, and every change must b | SRC-000010 | BLK-000437 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000170 | Be disabled by default | SRC-000010 | BLK-000438 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000171 | Require explicit administrator | SRC-000010 | BLK-000439 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000172 | Halt all new orders immediately while preserving history, po | SRC-000010 | BLK-000440 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000173 | Require an administrator action that is audited | SRC-000010 | BLK-000441 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000174 | Progress through promotion stages: research, backtest, walk- | SRC-000010 | BLK-000443 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000175 | Be evaluated by the risk engine and policy engine and, if ac | SRC-000010 | BLK-000445 | Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000176 | Be idempotent: a repeated client order id must return the ex | SRC-000010 | BLK-000446 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000177 | Support buy and sell sides, market | SRC-000010 | BLK-000447 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000178 | Limit order types, and must record the | SRC-000010 | BLK-000448 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000179 | Use a provider-neutral ExchangeAdapter interface | SRC-000010 | BLK-000449 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000180 | Exchange API keys must not | SRC-000010 | BLK-000450 | Networking, Security and cryptography | — | — | MAPPED | UNVERIFIED |
| REQ-000181 | Be IP allow-listed, must be rotatable and must never be | SRC-000010 | BLK-000451 | Identity and access management | — | — | MAPPED | UNVERIFIED |
| REQ-000182 | Must not claim live trading works until a real adapter is co | SRC-000010 | BLK-000452 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000183 | Be rejected with an explicit not-connected or disabled reaso | SRC-000010 | BLK-000453 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000184 | Track positions, average cost, realised and unrealised profi | SRC-000010 | BLK-000455 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000185 | Provide a compound-interest projection supporting simple and | SRC-000010 | BLK-000456 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000186 | Present projections separately from guarantees | SRC-000010 | BLK-000457 | Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000187 | Provide backtesting | SRC-000010 | BLK-000458 | Testing and verification, Education and documentation | — | — | MAPPED | UNVERIFIED |
| REQ-000188 | Support realistic fees | SRC-000010 | BLK-000459 | Testing and verification, Education and documentation | — | — | MAPPED | UNVERIFIED |
| REQ-000189 | Report metrics including total return, maximum drawdown | SRC-000010 | BLK-000460 | Monitoring and observability, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000190 | Expose a versioned REST API under /api/v1 | SRC-000010 | BLK-000462 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000191 | Support JSON payloads | SRC-000010 | BLK-000463 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000192 | Require authenticated sessions | SRC-000010 | BLK-000464 | Networking, Identity and access management | — | — | MAPPED | UNVERIFIED |
| REQ-000193 | Session management and expiry | SRC-000010 | BLK-000465 | Networking, Identity and access management | — | — | PROPOSED | UNVERIFIED |
| REQ-000194 | Support role-based access control for viewer | SRC-000010 | BLK-000466 | Networking, Identity and access management | — | — | MAPPED | UNVERIFIED |
| REQ-000195 | And administrator roles; unauthenticated requests be rejecte | SRC-000010 | BLK-000467 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000196 | Validate and normalise all inputs, enforce per-session rate  | SRC-000010 | BLK-000468 | Networking, Identity and access management | — | — | MAPPED | UNVERIFIED |
| REQ-000197 | Display account balances, trial balance, positions, orders,  | SRC-000010 | BLK-000469 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000198 | Allow a trader to post a journal entry and place a | SRC-000010 | BLK-000470 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000199 | Indicate clearly when data is simulated, when live mode is d | SRC-000010 | BLK-000471 | Networking, API and integration layers | — | — | MAPPED | UNVERIFIED |
| REQ-000200 | Provide health and readiness endpoints reporting mode, live  | SRC-000010 | BLK-000474 | API and integration layers, Monitoring and observability | — | — | MAPPED | UNVERIFIED |
| REQ-000201 | Log structured audit events for authentication, ledger, orde | SRC-000010 | BLK-000475 | Identity and access management, Administration | — | — | MAPPED | UNVERIFIED |
| REQ-000202 | Run without network access and without real trades | SRC-000010 | BLK-000476 | Networking, Monitoring and observability | — | — | MAPPED | UNVERIFIED |
| REQ-000203 | Be deployable as a self-contained service | SRC-000010 | BLK-000477 | Monitoring and observability, Testing and verification | — | — | MAPPED | UNVERIFIED |
| REQ-000204 | Support a persistent database volume and | SRC-000010 | BLK-000478 | Data management, Monitoring and observability | — | — | MAPPED | UNVERIFIED |
| REQ-000205 | Record consent, terms version, risk disclosures and data-ret | SRC-000010 | BLK-000480 | Administration, Governance and compliance | — | — | MAPPED | UNVERIFIED |
| REQ-000206 | Determine UK jurisdictional requirements before offering reg | SRC-000010 | BLK-000481 | Administration, Governance and compliance | — | — | MAPPED | UNVERIFIED |
| REQ-000207 | Must not promise guaranteed returns in any tier | SRC-000010 | BLK-000482 | Administration, Governance and compliance | — | — | MAPPED | UNVERIFIED |
| REQ-000208 | Subscription tiers be separated | SRC-000010 | BLK-000483 | Administration, Governance and compliance | — | — | MAPPED | UNVERIFIED |
| REQ-000209 | Enforce tenant isolation | SRC-000010 | BLK-000484 | Administration, Governance and compliance | — | — | MAPPED | UNVERIFIED |
| REQ-000210 | Settle every paper trade on a T+0 basis | SRC-000013 | BLK-000527 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000211 | Record fees separately from principal | SRC-000013 | BLK-000528 | Applications | — | — | MAPPED | UNVERIFIED |
| REQ-000212 | Approve before anything executes | SRC-000065 | BLK-000980 | AI and machine learning | — | — | MAPPED | UNVERIFIED |
| REQ-000213 (FIN-0001) | Double-entry ledger | SRC-000067 | BLK-001012 | Applications | LedgerService.post_entry, LedgerService.reverse_entry, LedgerService.post_entry, LedgerService.reverse_entry | — | IMPLEMENTED | UNVERIFIED |
| REQ-000214 (FIN-0002) | Deterministic risk engine gates every order | SRC-000067 | BLK-001013 | Applications | RiskEngine.evaluate_order, RiskEngine.evaluate_order | — | IMPLEMENTED | UNVERIFIED |
| REQ-000215 (FIN-0003) | AI proposes only and cannot bypass policy | SRC-000067 | BLK-001014 | AI and machine learning, Administration | PolicyEngine.evaluate_order, PolicyEngine.evaluate_limit_change, PolicyEngine.evaluate_order, PolicyEngine.evaluate_limit_change | — | IMPLEMENTED | UNVERIFIED |
| REQ-000216 (FIN-0004) | Research to paper to live promotion gate | SRC-000067 | BLK-001015 | Applications | SystemService.enable_live_mode, SystemService.set_promotion_stage, SystemService.enable_live_mode, SystemService.set_promotion_stage | — | IMPLEMENTED | UNVERIFIED |
| REQ-000217 (FIN-0005) | Emergency stop preserves history | SRC-000067 | BLK-001016 | Administration | SystemService.set_emergency_stop, SystemService.set_emergency_stop | — | IMPLEMENTED | UNVERIFIED |
