import io
import json
import os
import unittest
from contextlib import redirect_stdout

from helpers import EkeaTestCase, LEGACY, SOURCES

from ekae.cli import main


class TestCli(EkeaTestCase):
    def run_cli(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["--root", self.root, *args])
        return code, buf.getvalue()

    def test_init_status_run_query_search(self):
        code, out = self.run_cli("init", "--project", "cli-demo")
        self.assertEqual(code, 0)
        self.assertIn("Initialised", out)
        code, out = self.run_cli("run", SOURCES, "--project", "cli-demo", "--max-specs", "3")
        self.assertEqual(code, 0)
        self.assertIn("EKEA run complete", out)
        code, out = self.run_cli("status")
        self.assertIn("Coverage", out)
        code, out = self.run_cli("query", "REQ-000001")
        self.assertEqual(code, 0)
        rec = json.loads(out)
        self.assertEqual(rec["id"], "REQ-000001")
        code, out = self.run_cli("search", "synchronisation", "--limit", "3")
        self.assertEqual(code, 0)
        self.assertTrue(out.strip())

    def test_run_with_registry_and_json(self):
        code, out = self.run_cli("run", SOURCES, "--registry", LEGACY, "--json", "--no-export")
        self.assertEqual(code, 0)
        summary = json.loads(out)
        self.assertEqual(summary["steps"]["reconcile"][0]["preserved_legacy_ids"][0], "INF-0001")

    def test_spec_and_work_package_commands(self):
        self.run_cli("run", SOURCES, "--max-specs", "0", "--no-export")
        code, out = self.run_cli("spec", "REQ-000001")
        self.assertEqual(code, 0)
        self.assertIn("SPEC-000001", out)
        code, out = self.run_cli("work-package", "REQ-000001", "--repo", "demo-repo")
        self.assertEqual(code, 0)
        self.assertIn("WPK-000001", out)

    def test_decide_verify_export_report(self):
        self.run_cli("run", SOURCES, "--max-specs", "0", "--no-export", "--no-verify")
        code, out = self.run_cli("decide", "Use SQLite locally", "Store notes in SQLite with WAL.", "--accepted")
        self.assertEqual(code, 0)
        adr = out.strip()
        self.assertTrue(adr.startswith("ADR-"))
        code, out = self.run_cli("verify")
        self.assertEqual(code, 0)
        self.assertIn("PASS", out)
        code, out = self.run_cli("export")
        self.assertEqual(code, 0)
        self.assertIn("knowledge-base.json", out)
        code, out = self.run_cli("report")
        self.assertEqual(code, 0)
        self.assertIn("implementation_coverage", out)

    def test_reconcile_command(self):
        self.run_cli("init")
        code, out = self.run_cli("reconcile", LEGACY)
        self.assertEqual(code, 0)
        stats = json.loads(out)
        self.assertEqual(stats["imported_new"], 4)

    def test_query_missing_returns_nonzero(self):
        self.run_cli("init")
        code, _ = self.run_cli("query", "REQ-999999")
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
