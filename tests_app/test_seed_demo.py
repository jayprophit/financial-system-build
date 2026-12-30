"""Tests for `seed-demo` demo extras and idempotency."""
import io
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from financial_system.__main__ import main  # noqa: E402
from financial_system.db import connect  # noqa: E402


class TestSeedDemo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="fs-seed-")
        self.db = os.path.join(self.tmp, "seed.db")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _counts(self):
        conn = connect(self.db)
        try:
            return {t: conn.execute("SELECT COUNT(*) AS c FROM " + t).fetchone()["c"]
                    for t in ("users", "strategies", "alert_rules", "notifications", "equity_snapshots", "journal_entries")}
        finally:
            conn.close()

    def test_seed_demo_creates_extras_and_is_idempotent(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["seed-demo", "--db", self.db])
        self.assertEqual(rc, 0)
        first = self._counts()
        self.assertEqual(first["users"], 3)
        self.assertEqual(first["strategies"], 1)
        self.assertEqual(first["alert_rules"], 1)
        self.assertGreaterEqual(first["notifications"], 1)
        self.assertGreaterEqual(first["equity_snapshots"], 1)
        self.assertGreaterEqual(first["journal_entries"], 1)
        # second run must not duplicate users, strategy, rule, notification or opening entry
        with redirect_stdout(io.StringIO()):
            rc2 = main(["seed-demo", "--db", self.db])
        self.assertEqual(rc2, 0)
        second = self._counts()
        for key in ("users", "strategies", "alert_rules", "notifications", "journal_entries"):
            self.assertEqual(second[key], first[key], key)
        # snapshots may grow by one per invocation (manual snapshot), which is fine
        self.assertGreaterEqual(second["equity_snapshots"], first["equity_snapshots"])


if __name__ == "__main__":
    unittest.main()
