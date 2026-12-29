# Coverage and Progress Report

Generated: 2026-12-29T11:22:59Z

Percentages are shown only where a denominator exists; `unknown` means the denominator is zero or not measurable.

| Metric | Progress | Percent | Scope | Method |
| --- | --- | --- | --- | --- |
| source_ingestion_coverage | 9/9 | 100.0% | all non-binary sources discovered in this build | sources with an archived copy and successfully parsed text / non-binary sources discovered |
| extraction_coverage | 8/9 | 88.9% | parsed text sources | parsed sources that produced at least one registered building block / parsed sources |
| registration_coverage | 72/72 | 100.0% | extracted candidate items registered as canonical building blocks | canonical BLK records / canonical BLK records (candidates skipped as duplicates are reported separately) |
| architecture_mapping_coverage | 72/72 | 100.0% | all building blocks | blocks mapped to at least one of the 40 protocol architecture layers / all blocks |
| architecture_layer_breadth | 18/40 | 45.0% | 40 protocol architecture layers | layers referenced by at least one block / 40 layers |
| specification_coverage | 18/18 | 100.0% | source-defined (non-proposed) requirements | requirements with a generated specification / source-defined requirements |
| implementation_coverage | 0/18 | 0.0% | source-defined requirements | requirements with a linked implementation reference or IMPLEMENTS/SATISFIES edge / source-defined requirements |
| integration_coverage | 0/18 | 0.0% | source-defined requirements | requirements whose lifecycle is INTEGRATED or later / source-defined requirements |
| testing_coverage | 0/18 | 0.0% | source-defined requirements | requirements linked to an executed test result / source-defined requirements |
| independent_verification_coverage | 0/18 | 0.0% | source-defined requirements | requirements linked via VERIFIED_BY to a PASSING independent verification record / source-defined requirements |
| acceptance_coverage | 0/18 | 0.0% | source-defined requirements | requirements with acceptance_status ACCEPTED / source-defined requirements |

## Inventory counts

- **sources_discovered**: 10
- **sources_accessible**: 9
- **sources_processed**: 9
- **sources_partial**: 3
- **sources_inaccessible**: 1
- **building_blocks**: 72
- **requirements**: 28
- **source_defined_requirements**: 18
- **proposed_requirements**: 10
- **tests_registered**: 3
- **tests_executed**: 0
- **verification_records**: 0
- **gaps**: 5

## Registry counts

- REQ: 28
- CAP: 6
- FNC: 4
- CMP: 1
- DAT: 4
- CFG: 10
- TST: 3
- RSK: 1
- ADR: 1
- GAP: 5
- KNW: 9

## Architecture layers used

Storage and file systems, Networking, Security and cryptography, Identity and access management, Middleware, Data management, API and integration layers, Distributed computing, Cloud infrastructure, Edge computing, Automation, User interfaces, Applications, Administration, Monitoring and observability, Testing and verification, Deployment and distribution, Updates and maintenance

## Traceability findings

- **requirements_without_implementation**: 18 — REQ-000001, REQ-000002, REQ-000004, REQ-000006, REQ-000008, REQ-000012, REQ-000013, REQ-000014 …
- **implementations_without_requirements**: 0
- **components_without_tests**: 5 — CMP-000001, FNC-000001, FNC-000002, FNC-000003, FNC-000004
- **tests_without_acceptance_criteria**: 3 — TST-000001, TST-000002, TST-000003
- **dependencies_without_providers**: 0
- **interfaces_without_consumers**: 0
- **features_without_evidence**: 0
- **documents_without_extracted_records**: 4 — SRC-000004, SRC-000006, SRC-000007, SRC-000009
- **building_blocks_without_architecture_mappings**: 0
- **completed_claims_without_verification**: 0
- **requirements_without_source**: 0

## Graph analysis

- nodes: 174
- edges: 434
- dangling edges: 0
- cycles (DEPENDS_ON/REQUIRES/PROPOSED_FROM): 0
- orphan blocks: 0
- unverified completion claims: 0
