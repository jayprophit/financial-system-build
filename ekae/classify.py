"""Evidence and information classification (protocol section 5).

Every item gets an evidence class, a confidence level and the BASIS for that
confidence. Proposals, research concepts and document descriptions are never
recorded as proof of a functioning implementation.
"""

from __future__ import annotations

from typing import Tuple

from .ids import EVIDENCE_CLASSES

PROPOSAL_HEADING = ("proposal", "future", "idea", "roadmap", "possible", "vision", "could", "someday", "maybe")
REQ_HEADING = ("requirement", "specification", "spec ", "scope", "acceptance", "feature", "must", "shall", "functional")


def classify_item(item: dict, source: dict) -> Tuple[str, str, str]:
    """Return (evidence_class, confidence, basis)."""
    kind = item.get("kind", "")
    stype = source.get("source_type", "")
    heading = (item.get("section") or "").lower()
    text = item.get("text", "")
    low = text.lower()

    existing = item.get("evidence_class")
    if existing in EVIDENCE_CLASSES:
        return existing, item.get("confidence", "MEDIUM"), item.get("confidence_basis", "")

    if kind in ("function", "component", "code_block"):
        return ("EXISTING_IMPLEMENTATION", "HIGH",
                "symbol present in source code; implementation existence only, not tested or verified")

    if kind == "requirement":
        if item.get("extra", {}).get("legacy_id"):
            return ("USER_DEFINED_REQUIREMENT", "HIGH", "imported from an existing structured requirement registry")
        modal = (item.get("extra", {}).get("modal") or "").lower()
        if modal in ("must", "shall", "must not", "shall not", "is required to", "are required to", "is required", "are required"):
            return ("USER_DEFINED_REQUIREMENT", "HIGH", f"normative modal verb '{modal}' in source document")
        if modal in ("should", "should not", "ought to", "needs to", "need to", "will need to"):
            return ("USER_DEFINED_REQUIREMENT", "MEDIUM", f"recommendation modal verb '{modal}' in source document")
        if any(h in heading for h in PROPOSAL_HEADING) or any(w in low for w in ("could ", "might ", "possibly ", "future ")):
            return ("PROPOSED_IMPLEMENTATION", "LOW", "proposal language in source; not an approved requirement")
        return ("DOCUMENTED_FACT", "LOW", "requirement-like sentence without a normative modal verb")

    if kind == "capability":
        if any(w in low for w in ("could ", "might ", "may ", "maybe ", "would ", "future ", "idea ", "someday ", "perhaps ")):
            return ("PROPOSED_IMPLEMENTATION", "LOW", "speculative/idea language in source; not an approved requirement")
        if any(h in heading for h in REQ_HEADING):
            return ("USER_DEFINED_REQUIREMENT", "MEDIUM", "listed capability under a requirements/scope heading")
        if any(h in heading for h in PROPOSAL_HEADING):
            return ("PROPOSED_IMPLEMENTATION", "LOW", "listed idea under a proposal heading")
        return ("DOCUMENTED_FACT", "MEDIUM", "bullet item describing a documented capability or idea")

    if kind in ("concept", "knowledge"):
        return ("DOCUMENTED_FACT", "LOW", "informational text; no implementation evidence")

    if kind == "risk":
        return ("DOCUMENTED_FACT", "MEDIUM", "explicit risk statement in source")
    if kind == "constraint":
        return ("DOCUMENTED_FACT", "MEDIUM", "explicit constraint statement in source")
    if kind == "assumption":
        return ("ASSUMPTION", "LOW", "explicit assumption in source")
    if kind == "decision":
        return ("DESIGN_DECISION", "MEDIUM", "explicit decision statement in source")
    if kind == "question":
        return ("UNKNOWN", "LOW", "open question; insufficient evidence")
    if kind == "data":
        return ("DOCUMENTED_FACT", "MEDIUM", "structured data extracted from source")
    if kind == "data_row":
        return ("DOCUMENTED_FACT", "MEDIUM", "table row extracted from source")

    if stype in ("jsonl", "log"):
        return ("DOCUMENTED_FACT", "LOW", "data/log record")
    return ("UNKNOWN", "LOW", "insufficient evidence to classify")
