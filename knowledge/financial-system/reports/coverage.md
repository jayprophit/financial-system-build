# Coverage and Progress Report

Generated: 2026-12-30T04:24:34Z

Percentages are shown only where a denominator exists; `unknown` means the denominator is zero or not measurable.

| Metric | Progress | Percent | Scope | Method |
| --- | --- | --- | --- | --- |
| source_ingestion_coverage | 66/66 | 100.0% | all non-binary sources discovered in this build | sources with an archived copy and successfully parsed text / non-binary sources discovered |
| extraction_coverage | 55/66 | 83.3% | parsed text sources | parsed sources that produced at least one registered building block / parsed sources |
| registration_coverage | 1016/1016 | 100.0% | extracted candidate items registered as canonical building blocks | canonical BLK records / canonical BLK records (candidates skipped as duplicates are reported separately) |
| architecture_mapping_coverage | 1016/1016 | 100.0% | all building blocks | blocks mapped to at least one of the 40 protocol architecture layers / all blocks |
| architecture_layer_breadth | 30/40 | 75.0% | 40 protocol architecture layers | layers referenced by at least one block / 40 layers |
| specification_coverage | 205/205 | 100.0% | source-defined (non-proposed) requirements | requirements with a generated specification / source-defined requirements |
| implementation_coverage | 5/205 | 2.4% | source-defined requirements | requirements with a linked implementation reference or IMPLEMENTS/SATISFIES edge / source-defined requirements |
| integration_coverage | 0/205 | 0.0% | source-defined requirements | requirements whose lifecycle is INTEGRATED or later / source-defined requirements |
| testing_coverage | 0/205 | 0.0% | source-defined requirements | requirements linked to an executed test result / source-defined requirements |
| independent_verification_coverage | 0/205 | 0.0% | source-defined requirements | requirements linked via VERIFIED_BY to a PASSING independent verification record / source-defined requirements |
| acceptance_coverage | 0/205 | 0.0% | source-defined requirements | requirements with acceptance_status ACCEPTED / source-defined requirements |

## Inventory counts

- **sources_discovered**: 67
- **sources_accessible**: 66
- **sources_processed**: 66
- **sources_partial**: 3
- **sources_inaccessible**: 1
- **building_blocks**: 1016
- **requirements**: 217
- **source_defined_requirements**: 205
- **proposed_requirements**: 6
- **tests_registered**: 8
- **tests_executed**: 0
- **verification_records**: 0
- **gaps**: 13

## Registry counts

- REQ: 217
- CAP: 102
- FNC: 397
- CMP: 24
- DAT: 25
- CFG: 24
- TST: 8
- RSK: 8
- ADR: 3
- GAP: 13
- KNW: 177

## Architecture layers used

Physical hardware, Process management, Storage and file systems, Networking, Containerisation, Security and cryptography, Identity and access management, Runtime environments, Middleware, Data management, Communication protocols, API and integration layers, Cloud infrastructure, AI and machine learning, Agent orchestration, Automation, Graphics and rendering, Audio and video, Application frameworks, User interfaces, Applications, Developer tools, Administration, Settings and configuration, Monitoring and observability, Testing and verification, Deployment and distribution, Updates and maintenance, Governance and compliance, Education and documentation

## Traceability findings

- **requirements_without_implementation**: 206 — REQ-000001, REQ-000002, REQ-000003, REQ-000004, REQ-000005, REQ-000006, REQ-000007, REQ-000008 …
- **implementations_without_requirements**: 1 — BLK-000202
- **components_without_tests**: 420 — CMP-000002, CMP-000003, CMP-000004, CMP-000005, CMP-000006, CMP-000007, CMP-000008, CMP-000009 …
- **tests_without_acceptance_criteria**: 8 — TST-000001, TST-000002, TST-000003, TST-000004, TST-000005, TST-000006, TST-000007, TST-000008
- **dependencies_without_providers**: 0
- **interfaces_without_consumers**: 0
- **features_without_evidence**: 0
- **documents_without_extracted_records**: 51 — SRC-000007, SRC-000011, SRC-000012, SRC-000014, SRC-000015, SRC-000016, SRC-000017, SRC-000018 …
- **building_blocks_without_architecture_mappings**: 0
- **completed_claims_without_verification**: 5 — REQ-000213, REQ-000214, REQ-000215, REQ-000216, REQ-000217
- **requirements_without_source**: 0

## Graph analysis

- nodes: 2114
- edges: 5899
- dangling edges: 0
- cycles (DEPENDS_ON/REQUIRES/PROPOSED_FROM): 0
- orphan blocks: 0
- unverified completion claims: 0
