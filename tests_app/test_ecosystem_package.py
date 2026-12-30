"""Drift + contract tests for the ecosystem knowledge package."""
import hashlib
import io
import json
import os
import sys
import unittest
import warnings
from contextlib import redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

PKG = os.path.join(ROOT, "ecosystem", "financial-system-build.package.json")


class TestEcosystemPackage(unittest.TestCase):
    def _hash(self):
        with open(PKG, "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()

    def test_package_is_present_and_consistent_with_sources(self):
        self.assertTrue(os.path.exists(PKG))
        with open(PKG, encoding="utf-8") as fh:
            pkg = json.load(fh)
        self.assertEqual(pkg["schema"], "ecosystem.knowledge-package/v1")
        self.assertEqual(pkg["project"], "financial-system-build")
        with open(os.path.join(ROOT, "financial_system", "openapi.json"), encoding="utf-8") as fh:
            openapi = json.load(fh)
        self.assertEqual(pkg["api"]["path_count"], len(openapi["paths"]))
        self.assertEqual(pkg["api"]["version"], openapi["info"]["version"])
        with open(os.path.join(ROOT, "knowledge", "financial-system", "showcase.json"), encoding="utf-8") as fh:
            showcase = json.load(fh)
        self.assertEqual(pkg["knowledge"]["block_count"], len(showcase["block_ids"]))
        self.assertEqual(pkg["knowledge"]["requirement_count"], len(showcase["requirement_ids"]))
        self.assertEqual(set(pkg["legacy_ids_preserved"]), {"FIN-0001", "FIN-0002", "FIN-0003", "FIN-0004", "FIN-0005"})
        self.assertTrue(pkg["knowledge"]["verification_pass"])
        self.assertGreaterEqual(len(pkg["capabilities"]), 7)
        self.assertGreaterEqual(len(pkg["blockers_environment"]), 4)
        rules = " ".join(pkg["integration_rules"]).lower()
        self.assertIn("ai proposes only", rules)
        self.assertIn("no guaranteed returns", rules)

    def test_export_script_is_deterministic_and_closes_handles(self):
        before = self._hash()
        scripts = os.path.join(ROOT, "scripts")
        if scripts not in sys.path:
            sys.path.insert(0, scripts)
        import export_ecosystem_package as exporter
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ResourceWarning)
            with redirect_stdout(io.StringIO()):
                exporter.main()
            unclosed = [w for w in caught if issubclass(w.category, ResourceWarning)
                        and "unclosed file" in str(w.message)]
        self.assertEqual(unclosed, [], "export must not leak open file handles (FIN-F001)")
        self.assertEqual(self._hash(), before, "run `python3 scripts/export_ecosystem_package.py` and commit the result")

    def test_exporter_uses_context_managers_for_all_reads(self):
        path = os.path.join(ROOT, "scripts", "export_ecosystem_package.py")
        with open(path, encoding="utf-8") as fh:
            src = fh.read()
        self.assertNotRegex(src, r"json\.load\(\s*open\(")
        self.assertNotRegex(src, r"=\s*open\([^)]*\)\.read\(\)")
        self.assertIn("with open(", src)


if __name__ == "__main__":
    unittest.main()
