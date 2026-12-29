# Verification Report — VRF-000001

Result: **PASS**

Executed: 2026-12-29T20:59:49Z

Environment: Python 3.12.16 on Linux-6.18.64-x86_64-with-glibc2.41

| Check | Result | Detail |
| --- | --- | --- |
| id_format_and_uniqueness | PASS | 1661 registry ids checked; duplicates/invalid: [] |
| registry_bidirectional_links | PASS | 0 problems; e.g. [] |
| referential_integrity | PASS | 4677 edges; dangling 0: [] |
| lifecycle_state_validity | PASS | invalid lifecycle states: [] |
| no_completion_claims_without_evidence | PASS | claims at TESTED/VERIFIED/ACCEPTED without evidence: [] |
| provenance_resolvable | PASS | blocks without resolvable provenance: [] |
| archived_source_integrity | PASS | 52 archived sources checksum-verified; mismatches: [] |
| dedupe_index_integrity | PASS | 1570 dedupe index entries; dangling: [] |
| untrusted_content_contained | PASS | instruction-like content flagged in 0 source(s) and treated as data only: [] |

This verifies the internal consistency of the knowledge base. It does not assert that any downstream system implements the registered requirements.
