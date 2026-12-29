"""Disposable CLI recovery tests; no deployment or external financial activity."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest


class TestRecoveryBoundary(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db = self.root / "demo.db"
        self.assertEqual(self.cli("seed-demo", "--db", self.db).returncode, 0)

    def cli(self, *args):
        return subprocess.run([sys.executable, "-m", "financial_system", *map(str, args)],
                              capture_output=True, text=True, timeout=15)

    def reject(self, result, code):
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn(code, result.stderr)

    def test_existing_backup_and_restore_targets_are_unchanged(self):
        backup = self.root / "backup.db"
        self.assertEqual(self.cli("backup", "--db", self.db, "--out", backup).returncode, 0)
        original = backup.read_bytes()
        self.reject(self.cli("backup", "--db", self.db, "--out", backup), "destination_exists")
        self.assertEqual(backup.read_bytes(), original)
        target = self.root / "existing.db"
        target.write_bytes(b"do not replace")
        self.reject(self.cli("restore", "--input", backup, "--db", target), "destination_exists")
        self.assertEqual(target.read_bytes(), b"do not replace")

    def test_unrelated_sqlite_and_tampered_audit_do_not_create_destination(self):
        unrelated = self.root / "unrelated.db"
        with closing(sqlite3.connect(unrelated)) as conn, conn:
            conn.execute("CREATE TABLE notes (text TEXT)")
        target = self.root / "recovered.db"
        self.reject(self.cli("restore", "--input", unrelated, "--db", target), "backup_schema_invalid")
        self.assertFalse(target.exists())
        self.reject(self.cli("backup", "--db", unrelated, "--out", target), "backup_schema_invalid")
        self.assertFalse(target.exists())
        backup = self.root / "backup.db"
        self.assertEqual(self.cli("backup", "--db", self.db, "--out", backup).returncode, 0)
        with closing(sqlite3.connect(backup)) as conn, conn:
            conn.execute("UPDATE audit_log SET detail='tampered' WHERE id=(SELECT MIN(id) FROM audit_log)")
        self.reject(self.cli("restore", "--input", backup, "--db", target), "backup_audit_invalid")
        self.assertFalse(target.exists())

    def test_recorded_migration_with_missing_table_is_rejected(self):
        backup = self.root / "backup.db"
        self.assertEqual(self.cli("backup", "--db", self.db, "--out", backup).returncode, 0)
        with closing(sqlite3.connect(backup)) as conn, conn:
            conn.execute("DROP TABLE equity_snapshots")
        target = self.root / "recovered.db"
        self.reject(self.cli("restore", "--input", backup, "--db", target), "backup_schema_invalid")
        self.assertFalse(target.exists())

    def test_older_known_migration_prefix_restores_without_upgrade(self):
        from financial_system.migrations import MIGRATIONS_DIR
        legacy = self.root / "legacy.db"
        with closing(sqlite3.connect(legacy)) as conn, conn:
            conn.execute("CREATE TABLE schema_migrations (version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
            conn.executescript((Path(MIGRATIONS_DIR) / "001_init.sql").read_text(encoding="utf-8"))
            conn.execute("INSERT INTO schema_migrations VALUES ('001_init', 'test')")
        target = self.root / "recovered-legacy.db"
        self.assertEqual(self.cli("restore", "--input", legacy, "--db", target).returncode, 0)
        with closing(sqlite3.connect(target)) as conn:
            self.assertEqual(conn.execute("SELECT version FROM schema_migrations").fetchall(), [("001_init",)])
            self.assertIsNone(conn.execute("SELECT name FROM sqlite_schema WHERE name='equity_snapshots'").fetchone())

    def test_unresolved_foreign_key_and_unknown_migration_rejected(self):
        backup = self.root / "backup.db"
        self.assertEqual(self.cli("backup", "--db", self.db, "--out", backup).returncode, 0)
        with closing(sqlite3.connect(backup)) as conn, conn:
            conn.execute("PRAGMA foreign_keys=OFF")
            conn.execute("UPDATE sessions SET user_id=-1")
        target = self.root / "recovered.db"
        self.reject(self.cli("restore", "--input", backup, "--db", target), "backup_integrity_failed")
        self.assertFalse(target.exists())
        with closing(sqlite3.connect(backup)) as conn, conn:
            conn.execute("INSERT INTO schema_migrations(version, applied_at) VALUES ('999_unknown','test')")
        self.reject(self.cli("restore", "--input", backup, "--db", target), "backup_schema_invalid")
        self.assertFalse(target.exists())

    def test_existing_sidecar_blocks_restore(self):
        backup = self.root / "backup.db"
        self.assertEqual(self.cli("backup", "--db", self.db, "--out", backup).returncode, 0)
        target = self.root / "recovered.db"
        sidecar = Path(str(target) + "-wal")
        sidecar.write_bytes(b"preserve existing WAL")
        self.reject(self.cli("restore", "--input", backup, "--db", target), "destination_exists")
        self.assertFalse(target.exists())
        self.assertEqual(sidecar.read_bytes(), b"preserve existing WAL")

    def test_roundtrip_special_path_digest_and_readiness(self):
        backup, restored = self.root / "backup #100%.db", self.root / "restored #100%.db"
        result = self.cli("backup", "--db", self.db, "--out", backup)
        self.assertEqual(result.returncode, 0, result.stderr)
        info = json.loads(result.stdout)
        self.assertEqual(info["sha256"], hashlib.sha256(backup.read_bytes()).hexdigest())
        result = self.cli("restore", "--input", backup, "--db", restored)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["sha256"], hashlib.sha256(restored.read_bytes()).hexdigest())
        import threading
        from urllib.request import build_opener, ProxyHandler, Request
        from financial_system.api import make_server
        from financial_system.db import connect
        from financial_system.store_audit import verify_audit_chain
        server = make_server(str(restored), host="127.0.0.1", port=0)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        origin = f"http://127.0.0.1:{server.server_address[1]}"
        opener = build_opener(ProxyHandler({}))

        def request(path, payload=None, token=None):
            headers = {}
            if token:
                headers["Authorization"] = f"Bearer {token}"
            body = None
            if payload is not None:
                headers["Content-Type"] = "application/json"
                body = json.dumps(payload).encode()
            with opener.open(Request(origin + path, data=body, headers=headers), timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                return json.load(resp)

        try:
            health = request("/api/v1/health")
            self.assertEqual(health["mode"], "paper")
            self.assertFalse(health["live_enabled"])
            self.assertEqual(health["live_adapter"], "not-connected")
            self.assertTrue(request("/api/v1/ready")["ready"])
            login = request("/api/v1/auth/login",
                            {"email": "viewer@example.test", "password": "viewer-pass-123"})
            self.assertTrue(request("/api/v1/audit/verify", token=login["token"])["valid"])
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=5)
        conn = connect(str(restored))
        try:
            self.assertTrue(verify_audit_chain(conn)[0])
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 0)
        finally:
            conn.close()

    def test_concurrent_cli_publish_has_one_winner(self):
        from concurrent.futures import ThreadPoolExecutor
        backup = self.root / "shared.db"
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.cli("backup", "--db", self.db, "--out", backup), range(2)))
        self.assertEqual(sorted(r.returncode for r in results), [0, 2])
        self.assertIn("destination_exists", next(r.stderr for r in results if r.returncode == 2))
        success = json.loads(next(r.stdout for r in results if r.returncode == 0))
        self.assertEqual(success["sha256"], hashlib.sha256(backup.read_bytes()).hexdigest())
        self.assertFalse(list(self.root.glob(".financial-recovery-*")))

    def test_online_wal_snapshot_and_private_file(self):
        from financial_system.db import connect
        from financial_system.store_audit import audit
        conn = connect(str(self.db))
        self.addCleanup(conn.close)
        conn.execute("PRAGMA wal_autocheckpoint=0")
        audit(conn, "test", "test.recovery_marker", {"synthetic": True})
        self.assertTrue(Path(str(self.db) + "-wal").exists())
        backup = self.root / "wal-backup.db"
        result = self.cli("backup", "--db", self.db, "--out", backup)
        self.assertEqual(result.returncode, 0, result.stderr)
        with closing(sqlite3.connect(backup)) as copied:
            self.assertEqual(copied.execute("SELECT COUNT(*) FROM audit_log WHERE action='test.recovery_marker'").fetchone()[0], 1)
            self.assertEqual(copied.execute("PRAGMA journal_mode").fetchone()[0], "delete")
        self.assertFalse(Path(str(backup) + "-wal").exists())
        if os.name == "posix":
            self.assertEqual(backup.stat().st_mode & 0o777, 0o600)

    def test_samefile_and_symlink_aliases_are_rejected_without_writes(self):
        alias = self.root / "alias.db"
        try:
            os.link(self.db, alias)
        except (NotImplementedError, OSError) as exc:
            self.skipTest(f"hardlinks unavailable: {exc}")
        self.reject(self.cli("backup", "--db", self.db, "--out", alias), "destination_exists")
        self.assertTrue(os.path.samefile(self.db, alias))
        symlink = self.root / "linked.db"
        try:
            symlink.symlink_to(self.db)
        except (NotImplementedError, OSError):
            return
        self.reject(self.cli("restore", "--input", self.db, "--db", symlink), "destination_exists")
        self.assertTrue(symlink.is_symlink())
