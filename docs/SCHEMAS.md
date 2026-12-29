# Record schemas

JSON Schemas live in `schemas/`. They are descriptive (the engine does not depend on a validator);
the test-suite enforces the same invariants directly.

## Source (`SRC-000001`)

Key fields: `id`, `name`, `original_filename`, `source_type`, `original_location`, `origin`,
`repository`, `content_checksum` (`sha256:…`), `size_bytes`, `processing_status`
(`INGESTED` | `PARTIAL` | `INACCESSIBLE`), `extraction_coverage` (0..1 or `null` = unknown),
`extracted_characters`, `known_limitations`, `parser`, `parse_error`, `trust_level`
(`UNTRUSTED_CONTENT`), `untrusted_instruction_flags[]`, `archived_path`, `extraction_path`,
`duplicate_of`, `related_sources[]`, `runs[]`, `content_ref`.

## Building block (`BLK-000001`)

All protocol §6 fields are always present: `id`, `name`, `description`, `category`, `subcategory`,
`type`, `hierarchy_level`, `hierarchy_rank`, `purpose`, `source_refs[]`, `evidence_class`,
`evidence_confidence`, `confidence_basis`, `functional_requirements`, `non_functional_requirements`,
`inputs`, `outputs`, `processing_logic`, `dependencies`, `interfaces`, `consumers`, `providers`,
`preconditions`, `postconditions`, `configuration`, `security_requirements`, `failure_conditions`,
`error_handling`, `platform_compatibility`, `hardware_compatibility`, `implementation_location`,
`acceptance_criteria[]`, `test_requirements`, `current_status`, `lifecycle_status`,
`verification_status`, `acceptance_status`, `priority`, `risk_level`, `owner`,
`architecture_layers[]`, `flags[]`, `legacy_ids[]`, `duplicate_refs[]`, `registry_record`,
`version`, `version_history[]`, `created_at`, `updated_at`.

Unknown facts are the literal string `UNKNOWN` (or an empty list), never a guess.

## Requirement (`REQ-000001`)

`id`, `name`, `description`, `statement`, `building_block`, `source_refs[]`, `evidence_class`,
`confidence`, `confidence_basis`, `architecture_layers[]`, `category`, `priority`,
`requirement_type` (`functional` | `proposed_supporting`), `proposed` (bool),
`proposed_from` (base requirement for proposals), `acceptance_criteria[]` (each with `text` and
`status`: `PROPOSED_UNREVIEWED` | `IMPORTED_FROM_EXISTING_REGISTRY` | `APPROVED`),
`derived_from_compound_sentence`, `compound_parent_text`, `derived_atomic_index`,
`current_status`, `lifecycle_status`, `verification_status`, `acceptance_status`,
`implementation_status`, `implementation_refs[]`, `tests[]`, `evidence[]`, `dependencies[]`,
`interfaces[]`, `legacy_ids[]`, `legacy_status`, `reconciled_from`.

## Relationship edge

`id` (`REL-000001`), `src`, `rel`, `dst`, `evidence`, `version`, `verification_status`, `created_at`.
Relationship types are the 32 listed in `ekae/ids.py::RELATIONSHIP_TYPES`.

## Specification (markdown + `registries/_specs.json`)

`spec_id` (`SPEC-<n>`), `requirement_id`, `completeness` (`COMPLETE` | `INCOMPLETE`),
`missing_details[]`, `objective`, `scope`, `architecture`, `functional_behaviour`,
`non_functional_requirements`, `input_output_contracts`, `dependencies`, `interfaces`,
`configuration`, `security_model`, `failure_handling`, `performance_expectations`,
`platform_requirements`, `implementation_approach`, `testing_strategy`, `acceptance_criteria[]`,
`evidence_requirements[]`, `source_refs[]`, `path`.

## Work package (`WPK-000001`)

`id`, `title`, `requirements[]`, `building_blocks[]`, `specification`,
`target_repository`, `target_branch`, `target_files[]`, `required_changes[]`, `dependencies[]`,
`prerequisites[]`, `implementation_sequence[]`, `testing_requirements[]`,
`security_requirements[]`, `resource_requirements` (`paid_spend: 0`), `acceptance_criteria[]`,
`rollback_strategy`, `evidence_requirements[]`, `authorisation_boundaries` (`may_modify`,
`may_not`), `completion_conditions[]`, `status`, `lifecycle_status`, `priority`.

## Verification (`VRF-…`) and evidence (`EVD-…`)

`VRF`: `id`, `scope`, `result` (`PASS` | `FAIL`), `checks[]` (`check`, `result`, `detail`),
`independent` (bool), `executed` (true), `executed_at`, `environment` (`python`, `platform`,
`tool_version`, `protocol_version`, `schema_version`), `evidence[]`.
`EVD`: `id`, `evidence_type`, `result`, `command`, `environment`, `version`, `data`.

## Coverage metric

`numerator`, `denominator`, `unit`, `percent` (number or `null`), `scope`, `method`.
