"""Tests for WP-AUDIT-01 requirements audit artifact and classifier."""
import importlib.util
import json
import os
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("requirements_audit", ROOT / "scripts" / "requirements_audit.py")
ra = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ra)

AUDIT = ROOT / "knowledge" / "financial-system" / "requirements-audit.json"
AUDIT_MD = ROOT / "knowledge" / "financial-system" / "requirements-audit.md"
LEGACY = {"FIN-0001", "FIN-0002", "FIN-0003", "FIN-0004", "FIN-0005"}


class RequirementsAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(AUDIT, encoding="utf-8") as fh:
            cls.audit = json.load(fh)
        with open(ROOT / "knowledge" / "financial-system" / "showcase.json", encoding="utf-8") as fh:
            cls.showcase = json.load(fh)

    def test_classifier_rules_are_mutually_exclusive(self):
        self.assertEqual(ra.classify({"evidence_class": "USER_DEFINED_REQUIREMENT", "proposed": False}), "source_defined")
        self.assertEqual(ra.classify({"evidence_class": "USER_DEFINED_REQUIREMENT", "proposed": True}), "proposed")
        self.assertEqual(ra.classify({"evidence_class": "PROPOSED_IMPLEMENTATION", "proposed": True}), "proposed")
        self.assertEqual(ra.classify({"evidence_class": "DOCUMENTED_FACT", "proposed": False}), "documented_fact")
        self.assertEqual(ra.classify({"evidence_class": "SOMETHING_ELSE"}), "documented_fact")

    def test_counts_are_consistent_partition(self):
        a = self.audit
        c = a["classification_counts"]
        self.assertEqual(sum(c.values()), a["total_registered"])
        self.assertEqual(len(a["records"]), a["total_registered"])
        self.assertEqual(c["source_defined"] + c["proposed"] + c["documented_fact"], a["total_registered"])
        # cross-check against the coverage report counts (denominator = source-defined reqs)
        spec_cov = self.showcase["coverage"]["specification_coverage"]
        self.assertEqual(spec_cov["denominator"], c["source_defined"])
        self.assertEqual(spec_cov["numerator"], c["source_defined"], "all source-defined requirements have specs")
        self.assertEqual(c["documented_fact"], a["total_registered"] - c["source_defined"] - c["proposed"])

    def test_every_showcase_requirement_is_audited_exactly_once(self):
        ids = [r["id"] for r in self.audit["records"]]
        self.assertEqual(len(ids), len(set(ids)), "duplicate requirement ids in audit")
        self.assertEqual(set(ids), set(self.showcase["requirement_ids"]))
        for r in self.audit["records"]:
            self.assertIn(r["classification"], ("source_defined", "proposed", "documented_fact"))
            self.assertTrue(r["acceptance_status"])
            self.assertFalse(os.path.isabs(r["spec_path"] or ""), "audit must not leak absolute paths")

    def test_legacy_fin_ids_preserved_exactly(self):
        self.assertTrue(self.audit["legacy_ids_all_preserved"])
        self.assertEqual(set(self.audit["legacy_ids_found"]), LEGACY)
        self.assertEqual(set(self.audit["legacy_ids_expected"]), LEGACY)
        legacy_recs = [r for r in self.audit["records"] if r["legacy_ids"]]
        self.assertEqual(len(legacy_recs), 5)
        for r in legacy_recs:
            self.assertEqual(r["classification"], "source_defined")
            self.assertEqual(r["lifecycle_status"], "IMPLEMENTED")

    def test_documented_fact_noise_is_flagged_not_silently_dropped(self):
        docs = [r for r in self.audit["records"] if r["classification"] == "documented_fact"]
        self.assertEqual(len(docs), 6)
        self.assertEqual(self.audit["classification_counts"]["documented_fact"], 6)
        for r in docs:
            self.assertEqual(r["evidence_class"], "DOCUMENTED_FACT")
            self.assertFalse(r["proposed"])

    def test_no_independent_acceptance_claimed(self):
        self.assertEqual(self.audit["gaps"]["not_independently_accepted"], self.audit["total_registered"])
        for r in self.audit["records"]:
            self.assertNotEqual(r["acceptance_status"], "ACCEPTED")

    def test_markdown_summary_matches_json(self):
        with open(AUDIT_MD, encoding="utf-8") as fh:
            md = fh.read()
        c = self.audit["classification_counts"]
        self.assertIn("| source_defined | %d |" % c["source_defined"], md)
        self.assertIn("| proposed | %d |" % c["proposed"], md)
        self.assertIn("| documented_fact | %d |" % c["documented_fact"], md)
        self.assertIn("| **total** | **%d** |" % self.audit["total_registered"], md)


if __name__ == "__main__":
    unittest.main()
