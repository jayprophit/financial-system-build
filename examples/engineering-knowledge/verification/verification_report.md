# Verification Report — VRF-000001

Result: **PASS**

Executed: 2026-12-29T11:22:59Z

Environment: Python 3.14.7 on iPadOS-27.2.1-iPad13,10-arm64-64bit

| Check | Result | Detail |
| --- | --- | --- |
| id_format_and_uniqueness | PASS | 174 registry ids checked; duplicates/invalid: [] |
| registry_bidirectional_links | PASS | 0 problems; e.g. [] |
| referential_integrity | PASS | 434 edges; dangling 0: [] |
| lifecycle_state_validity | PASS | invalid lifecycle states: [] |
| no_completion_claims_without_evidence | PASS | claims at TESTED/VERIFIED/ACCEPTED without evidence: [] |
| provenance_resolvable | PASS | blocks without resolvable provenance: [] |
| archived_source_integrity | PASS | 10 archived sources checksum-verified; mismatches: [] |
| dedupe_index_integrity | PASS | 140 dedupe index entries; dangling: [] |
| untrusted_content_contained | PASS | instruction-like content flagged in 1 source(s) and treated as data only: ['SRC-000003'] |

This verifies the internal consistency of the knowledge base. It does not assert that any downstream system implements the registered requirements.
