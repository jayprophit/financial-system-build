"""Versioned schema migrations: every .sql file in migrations/ is applied once
and recorded in schema_migrations. Idempotent and safe to run at every start."""

from __future__ import annotations

import os
import re

from .store_audit import iso_now

MIGRATIONS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "migrations")


def migration_files() -> list:
    files = [f for f in os.listdir(MIGRATIONS_DIR) if re.fullmatch(r"\d{3}_.+\.sql", f)]
    return sorted(files)


def apply_migrations(conn) -> list:
    conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
    applied = {r["version"] for r in conn.execute("SELECT version FROM schema_migrations")}
    newly = []
    for name in migration_files():
        version = name[:-4]
        if version in applied:
            continue
        with open(os.path.join(MIGRATIONS_DIR, name), encoding="utf-8") as fh:
            sql = fh.read()
        conn.executescript(sql)
        conn.execute("INSERT INTO schema_migrations(version, applied_at) VALUES (?,?)", (version, iso_now()))
        newly.append(version)
    return newly
