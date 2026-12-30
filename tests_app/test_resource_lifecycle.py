"""FIN-F007 resource-lifecycle regression tests (SQLite connection ownership).

Static AST scan: every connection assigned from connect()/sqlite3.connect() in
financial_system/ and tests_app/ must be closed in the same function.
Runtime: backup/restore and db.connect close every tracked connection.
"""
import ast
import os
import sqlite3
import tempfile
import unittest
import weakref

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import sys
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

CONNECTORS = {"connect"}


def _is_connect_call(node):
    if not isinstance(node, ast.Call):
        return False
    f = node.func
    if isinstance(f, ast.Attribute) and f.attr == "connect":
        return True
    if isinstance(f, ast.Name) and f.id == "connect":
        return True
    return False


def _assigned_connections(fn):
    names = set()
    for node in ast.walk(fn):
        if isinstance(node, ast.Assign) and _is_connect_call(node.value):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    names.add(t.id)
    return names


def _closed_names(fn):
    closed = set()
    for node in ast.walk(fn):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "close":
            if isinstance(node.func.value, ast.Name):
                closed.add(node.func.value.id)
    return closed


def _returned_names(fn):
    names = set()
    for node in ast.walk(fn):
        if isinstance(node, ast.Return) and isinstance(node.value, ast.Name):
            names.add(node.value.id)
    return names


def _scan(directory, only_prefix="test_"):
    findings = []
    for fn in sorted(os.listdir(directory)):
        if not fn.endswith(".py"):
            continue
        if only_prefix and directory.endswith("tests_app") and not fn.startswith(only_prefix):
            continue
        path = os.path.join(directory, fn)
        with open(path, encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), filename=path)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                assigned = _assigned_connections(node) - _returned_names(node)
                if not assigned:
                    continue
                missing = assigned - _closed_names(node)
                if missing:
                    findings.append("%s:%s:%s unclosed=%s" % (fn, node.lineno, node.name, sorted(missing)))
    return findings


class ResourceLifecycleTests(unittest.TestCase):
    def test_all_connect_assignments_in_financial_system_close(self):
        findings = _scan(os.path.join(ROOT, "financial_system"), only_prefix="")
        self.assertEqual(findings, [], "unclosed SQLite connections: %s" % findings)

    def test_all_connect_assignments_in_tests_app_close(self):
        findings = _scan(os.path.join(ROOT, "tests_app"))
        self.assertEqual(findings, [], "unclosed SQLite connections: %s" % findings)

    def test_connect_factory_returns_closable_connection(self):
        from financial_system.db import connect
        tmp = tempfile.mkdtemp(prefix="fs-f007-")
        path = os.path.join(tmp, "t.db")
        conn = connect(path)
        try:
            conn.execute("CREATE TABLE t (x INTEGER)")
            conn.execute("INSERT INTO t VALUES (1)")
            self.assertEqual(conn.execute("SELECT COUNT(*) AS c FROM t").fetchone()["c"], 1)
        finally:
            conn.close()
        # closing twice is tolerated by sqlite3; connection is unusable only for new ops if needed
        self.assertIsInstance(conn, sqlite3.Connection)

    def test_backup_and_restore_leave_no_open_tracked_connections(self):
        from financial_system import backup as bk
        from financial_system.db import connect
        orig = sqlite3.connect
        reports = []

        class Tracked(sqlite3.Connection):
            def __init__(self, *a, **k):
                self._holder = {"closed": False}
                super().__init__(*a, **k)
                weakref.finalize(self, lambda h: None if h["closed"] else reports.append(1),
                                 self._holder)

            def close(self):
                self._holder["closed"] = True
                return super().close()

        tmp = tempfile.mkdtemp(prefix="fs-f007-bk-")
        dbp = os.path.join(tmp, "src.db")
        bkp = os.path.join(tmp, "bak.db")
        conn = connect(dbp)
        try:
            conn.execute("CREATE TABLE t (x INTEGER)")
            conn.execute("INSERT INTO t VALUES (7)")
        finally:
            conn.close()
        sqlite3.connect = lambda *a, **k: orig(*a, **dict(k, factory=Tracked))
        try:
            with open(bkp, "w"):
                pass
            # backup target must not pre-exist as empty file for a clean sqlite open; remove it
            os.remove(bkp)
            info = bk.backup_db(dbp, bkp)
            self.assertEqual(info["integrity"], "ok")
            res = bk.restore_db(os.path.join(tmp, "restored.db"), bkp)
            self.assertEqual(res["integrity"], "ok")
        finally:
            sqlite3.connect = orig
        import gc
        gc.collect()
        self.assertEqual(reports, [], "backup/restore left unclosed SQLite connections")


if __name__ == "__main__":
    unittest.main()
