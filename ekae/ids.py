"""Permanent identifiers and the universal registry table (protocol section 7).

Identifiers are NEVER regenerated because a source moves or is updated.
The ID ledger (registries/_id_ledger.json) is append-only: every allocated
number stays reserved forever.
"""

from __future__ import annotations

import re
from typing import Dict, Tuple

# prefix -> (registry key, human name, directory/plural label)
REGISTRIES: Dict[str, Tuple[str, str, str]] = {
    "SRC": ("sources", "Source Registry", "sources"),
    "DOC": ("documents", "Document Registry", "extracted"),
    "RES": ("research", "Research Registry", "research"),
    "KNW": ("knowledge", "Knowledge Registry", "extracted"),
    "BLK": ("building_blocks", "Building Block Registry", "registries/building-blocks"),
    "REQ": ("requirements", "Requirements Registry", "registries/requirements"),
    "CAP": ("capabilities", "Capability Registry", "registries"),
    "FTR": ("features", "Feature Registry", "registries"),
    "FNC": ("functions", "Function Registry", "registries"),
    "MEC": ("mechanisms", "Mechanism Registry", "registries"),
    "ARC": ("architecture", "Architecture Registry", "architecture"),
    "SYS": ("subsystems", "Subsystem Registry", "architecture"),
    "MOD": ("modules", "Module Registry", "registries"),
    "CMP": ("components", "Component Registry", "registries/components"),
    "APP": ("applications", "Application Registry", "registries"),
    "SVC": ("services", "Service Registry", "registries"),
    "API": ("apis", "API Registry", "registries/integrations"),
    "INT": ("interfaces", "Interface Registry", "registries"),
    "PRT": ("protocols", "Protocol Registry", "registries"),
    "ALG": ("algorithms", "Algorithm Registry", "registries"),
    "DAT": ("data", "Data Registry", "registries"),
    "SCH": ("schemas", "Schema Registry", "registries"),
    "CFG": ("configurations", "Configuration Registry", "registries/configurations"),
    "DEP": ("dependencies", "Dependency Registry", "registries/dependencies"),
    "ING": ("integrations", "Integration Registry", "registries/integrations"),
    "HDW": ("hardware", "Hardware Registry", "registries"),
    "PLT": ("platforms", "Platform Registry", "registries"),
    "DEV": ("devices", "Device Registry", "registries"),
    "AIM": ("ai_models", "AI Model Registry", "registries"),
    "AGT": ("agents", "Agent Registry", "registries"),
    "TOL": ("tools", "Tool Registry", "registries"),
    "SEC": ("security", "Security Registry", "registries/security"),
    "PER": ("permissions", "Permission Registry", "registries/security"),
    "WFL": ("workflows", "Workflow Registry", "registries"),
    "UIX": ("ui", "User Interface Registry", "registries"),
    "TST": ("tests", "Test Registry", "registries/tests"),
    "SIM": ("simulations", "Simulation Registry", "simulations"),
    "BEN": ("benchmarks", "Benchmark Registry", "simulations"),
    "EVD": ("evidence", "Evidence Registry", "evidence"),
    "RSK": ("risks", "Risk Registry", "risks"),
    "ISS": ("issues", "Issue Registry", "issues"),
    "GAP": ("gaps", "Gap Registry", "gaps"),
    "ADR": ("decisions", "Decision Registry", "decisions"),
    "EXP": ("experiments", "Experiment Registry", "research"),
    "FLR": ("failures", "Failure Registry", "failures"),
    "LIC": ("licences", "Licence Registry", "registries"),
    "DPL": ("deployments", "Deployment Registry", "implementation"),
    "WPK": ("work_packages", "Work Package Registry", "work-packages"),
    "VRF": ("verification", "Verification Registry", "verification"),
    "LRN": ("learning", "Learning Registry", "learning"),
}

PREFIX_BY_KIND: Dict[str, str] = {}
for _prefix, (_key, _name, _label) in REGISTRIES.items():
    PREFIX_BY_KIND[_key] = _prefix

ID_RE = re.compile(r"^([A-Z]{2,5})-(\d{4,})$")

LIFECYCLE_STATES = [
    "DISCOVERED", "INGESTED", "EXTRACTED", "CLASSIFIED", "REGISTERED", "MAPPED",
    "ANALYSED", "SPECIFIED", "APPROVED", "READY", "IMPLEMENTING", "IMPLEMENTED",
    "INTEGRATED", "TESTED", "VERIFIED", "INDEPENDENTLY VERIFIED", "ACCEPTED",
    "MAINTAINED",
]
AUX_STATES = [
    "BLOCKED", "PARTIAL", "FAILED", "UNVERIFIED", "EXPERIMENTAL", "SUPERSEDED",
    "DEPRECATED", "REJECTED", "ARCHIVED", "PROPOSED", "DRAFT", "INACCESSIBLE",
]
ALL_STATES = set(LIFECYCLE_STATES) | set(AUX_STATES)

EVIDENCE_CLASSES = [
    "DOCUMENTED_FACT", "VERIFIED_OBSERVATION", "USER_DEFINED_REQUIREMENT",
    "EXISTING_IMPLEMENTATION", "INDEPENDENTLY_VERIFIED_IMPLEMENTATION",
    "PROPOSED_IMPLEMENTATION", "DESIGN_DECISION", "RESEARCH_FINDING",
    "EXTERNAL_REFERENCE", "ASSUMPTION", "HYPOTHESIS", "EXPERIMENTAL_CONCEPT",
    "SPECULATION", "CONTRADICTORY", "DEPRECATED", "UNKNOWN",
]

RELATIONSHIP_TYPES = [
    "PART_OF", "CONTAINS", "IMPLEMENTS", "SATISFIES", "REQUIRES", "DEPENDS_ON",
    "PROVIDES", "CONSUMES", "CONNECTS_TO", "COMMUNICATES_WITH", "CONFIGURES",
    "CONTROLS", "EXTENDS", "INHERITS_FROM", "REPLACES", "SUPERSEDES",
    "CONFLICTS_WITH", "DUPLICATES", "DERIVED_FROM", "DOCUMENTED_BY",
    "TESTED_BY", "VERIFIED_BY", "SECURED_BY", "DEPLOYED_ON", "COMPATIBLE_WITH",
    "INCOMPATIBLE_WITH", "BLOCKED_BY", "LEARNED_FROM", "PROPOSED_FROM",
    "ADDRESSES_GAP", "EVIDENCED_BY", "DESCRIBED_BY",
]


def format_id(prefix: str, number: int) -> str:
    if prefix not in REGISTRIES:
        raise KeyError(f"unknown registry prefix: {prefix}")
    return f"{prefix}-{number:06d}"


def is_valid_id(value: str) -> bool:
    m = ID_RE.match(value or "")
    return bool(m and m.group(1) in REGISTRIES)


def prefix_of(value: str) -> str:
    m = ID_RE.match(value or "")
    return m.group(1) if m else ""


class IdLedger:
    """Append-only allocator. Existing external IDs (INF-..., GEN-REQ-...) are
    preserved verbatim as legacy_ids and never renumbered."""

    def __init__(self, counters: Dict[str, int] | None = None, ledger: list | None = None):
        self.counters: Dict[str, int] = dict(counters or {})
        self.ledger: list = list(ledger or [])

    def allocate(self, prefix: str, note: str = "") -> str:
        if prefix not in REGISTRIES:
            raise KeyError(f"unknown registry prefix: {prefix}")
        n = int(self.counters.get(prefix, 0)) + 1
        self.counters[prefix] = n
        ident = format_id(prefix, n)
        self.ledger.append({"id": ident, "note": note})
        return ident

    def reserve(self, prefix: str, number: int) -> None:
        """Reserve a number so it is never re-issued (imports, deletions)."""
        cur = int(self.counters.get(prefix, 0))
        if number > cur:
            self.counters[prefix] = number
            self.ledger.append({"id": format_id(prefix, number), "note": "reserved"})

    def to_dict(self) -> dict:
        return {"counters": self.counters, "ledger": self.ledger}

    @classmethod
    def from_dict(cls, data: dict) -> "IdLedger":
        return cls(data.get("counters", {}), data.get("ledger", []))
