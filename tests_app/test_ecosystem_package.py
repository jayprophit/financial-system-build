"""Drift + contract tests for the ecosystem knowledge package."""
import hashlib
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

PKG = os.path.join(ROOT, "ecosystem", "financial-system-build.package.json")


class TestEcosystemPackage(unittest.TestCase):
    def _hash(self):
        return hashlib.sha256(open(PKG, "rb").read()).hexdigest()

    def test_package_is_present_and_consistent_with_sources(self):
        self.assertTrue(os.path.exists(PKG))
        pkg = json.load(open(PKG, encoding="utf-8"))
        self.assertEqual(pkg["schema"], "ecosystem.knowledge-package/v1")
        self.assertEqual(pkg["project"], "financial-system-build")
        openapi = json.load(open(os.path.join(ROOT, "financial_system", "openapi.json"), encoding="utf-8"))
        self.assertEqual(pkg["api"]["path_count"], len(openapi["paths"]))
        self.assertEqual(pkg["api"]["version"], openapi["info"]["version"])
        showcase = json.load(open(os.path.join(ROOT, "knowledge", "financial-system", "showcase.json"), encoding="utf-8"))
        self.assertEqual(pkg["knowledge"]["block_count"], len(showcase["block_ids"]))
        self.assertEqual(pkg["knowledge"]["requirement_count"], len(showcase["requirement_ids"]))
        self.assertEqual(set(pkg["legacy_ids_preserved"]), {"FIN-0001", "FIN-0002", "FIN-0003", "FIN-0004", "FIN-0005"})
        self.assertTrue(pkg["knowledge"]["verification_pass"])
        self.assertGreaterEqual(len(pkg["capabilities"]), 7)
        self.assertGreaterEqual(len(pkg["blockers_environment"]), 4)
        rules = " ".join(pkg["integration_rules"]).lower()
        self.assertIn("ai proposes only", rules)
        self.assertIn("no guaranteed returns", rules)

    def test_export_script_is_deterministic(self):
        before = self._hash()
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import export_ecosystem_package as exporter
        import io
        from contextlib import redirect_stdout
        with redirect_stdout(io.StringIO()):
            exporter.main()
        self.assertEqual(self._hash(), before, "run `python3 scripts/export_ecosystem_package.py` and commit the result")


if __name__ == "__main__":
    unittest.main()
