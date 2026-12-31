"""Tests for WP-AUDIT-02 static traceability candidate map."""
import importlib.util
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("traceability_audit", ROOT / "scripts" / "traceability_audit.py")
ta = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ta)

MAP = ROOT / "knowledge" / "financial-system" / "traceability-map.json"
AUDIT = ROOT / "knowledge" / "financial-system" / "requirements-audit.json"


class TraceabilityMapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(MAP, encoding="utf-8") as fh:
            cls.map = json.load(fh)
        with open(AUDIT, encoding="utf-8") as fh:
            cls.audit = json.load(fh)

    def test_every_audited_requirement_has_one_row(self):
        ids = [r["id"] for r in self.map["records"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(ids), {r["id"] for r in self.audit["records"]})
        self.assertEqual(len(ids), 217)

    def test_classification_is_carried_over_unchanged(self):
        audit_cls = {r["id"]: r["classification"] for r in self.audit["records"]}
        for r in self.map["records"]:
            self.assertEqual(r["classification"], audit_cls[r["id"]])
        inv = self.map["inventory"]
        self.assertEqual((inv["source_defined"], inv["proposed"], inv["documented_fact"]), (205, 6, 6))

    def test_candidates_are_explicitly_unverified(self):
        for r in self.map["records"]:
            self.assertEqual(r["basis"], "lexical_candidate_unverified")
            for c in r["candidate_symbols"] + r["candidate_tests"]:
                self.assertGreaterEqual(c["score"], 2)
                self.assertTrue(c["file"])
                self.assertFalse(c["file"].startswith("/"))
        self.assertEqual(self.map["inventory"]["tests_executed_evidence"], 0)
        self.assertEqual(self.map["summary"]["independently_accepted"], 0)

    def test_registry_links_preserved_and_not_inflated(self):
        linked = [r for r in self.map["records"] if r["registry_implementation_symbols"]]
        self.assertEqual(len(linked), 5)
        self.assertEqual(self.map["summary"]["registry_linked_implementation"], 5)
        for r in linked:
            self.assertEqual(r["classification"], "source_defined")

    def test_summary_counts_match_rows(self):
        rows = self.map["records"]
        s = self.map["summary"]
        self.assertEqual(s["with_candidate_symbols"], sum(1 for r in rows if r["candidate_symbols"]))
        self.assertEqual(s["with_candidate_tests"], sum(1 for r in rows if r["candidate_tests"]))
        self.assertEqual(s["without_any_candidate"],
                         sum(1 for r in rows if not r["candidate_symbols"] and not r["candidate_tests"]))
        self.assertEqual(s["with_any_candidate"] + s["without_any_candidate"], len(rows))

    def test_symbol_and_test_discovery_is_nonempty(self):
        inv = self.map["inventory"]
        self.assertGreater(inv["source_symbols_scanned"], 100)
        self.assertGreaterEqual(inv["tests_discovered"], 221)

    def test_mapper_is_deterministic_and_fresh(self):
        fresh1 = ta.build_map()
        fresh2 = ta.build_map()
        self.assertEqual(json.dumps(fresh1, sort_keys=True), json.dumps(fresh2, sort_keys=True))
        # freshness gate: committed snapshot must equal a fresh build of the current tree
        self.assertEqual(json.dumps(fresh1, sort_keys=True), json.dumps(self.map, sort_keys=True),
                         "traceability-map.json is stale; run scripts/traceability_audit.py")


if __name__ == "__main__":
    unittest.main()
