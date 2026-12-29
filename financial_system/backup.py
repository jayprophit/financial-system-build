"""Verified, non-clobbering SQLite backup and restore to new paths."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import sqlite3
import tempfile

from .migrations import MIGRATIONS_DIR, migration_files
from .store_audit import ApiError, iso_now, verify_audit_chain


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _require_new_destination(path: Path) -> None:
    # An existing link (even dangling), file, or SQLite sidecar is not ours to
    # overwrite/remove. Recovery is into a fresh path, never an active database.
    for suffix in ("", "-wal", "-shm", "-journal"):
        if os.path.lexists(str(path) + suffix):
            raise ApiError(409, "destination_exists", "choose a new destination without existing files or SQLite sidecars")


def _verify_financial_schema(conn: sqlite3.Connection) -> None:
    """Compare to the trusted schema for the recorded migration prefix.

    This is compatibility checking, not authentication of a hostile database.
    Extra application tables are retained, but a missing/altered known table
    or incompatible migration history cannot be returned as a valid backup.
    """
    migrations = {r[0] for r in conn.execute("SELECT version FROM schema_migrations")}
    known = [name[:-4] for name in migration_files()]
    if not migrations or migrations != set(known[:len(migrations)]):
        raise ApiError(422, "backup_schema_invalid", "unsupported or incomplete financial migration history")
    reference = sqlite3.connect(":memory:")
    try:
        reference.execute("CREATE TABLE schema_migrations (version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
        for version in known[:len(migrations)]:
            with open(Path(MIGRATIONS_DIR) / (version + ".sql"), encoding="utf-8") as fh:
                reference.executescript(fh.read())
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
        required = {r[0] for r in reference.execute(
            "SELECT name FROM sqlite_schema WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        if not required.issubset(tables):
            raise ApiError(422, "backup_schema_invalid", "copied database is missing financial application tables")
        for table in required:
            # Table names originate exclusively from the repository migrations.
            ident = '"' + table.replace('"', '""') + '"'
            for pragma in ("table_info", "foreign_key_list"):
                expected = [tuple(row) for row in reference.execute(f"PRAGMA {pragma}({ident})")]
                actual = [tuple(row) for row in conn.execute(f"PRAGMA {pragma}({ident})")]
                if actual != expected:
                    raise ApiError(422, "backup_schema_invalid", "copied database has an incompatible financial table")
    finally:
        reference.close()


def _verify_snapshot(conn: sqlite3.Connection) -> None:
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA trusted_schema=OFF")
    checks = conn.execute("PRAGMA integrity_check").fetchall()
    if len(checks) != 1 or checks[0][0] != "ok":
        raise ApiError(422, "backup_integrity_failed", "copied database failed SQLite integrity check")
    try:
        _verify_financial_schema(conn)
        valid, _, _ = verify_audit_chain(conn)
        fk_error = conn.execute("PRAGMA foreign_key_check").fetchone()
    except sqlite3.DatabaseError as exc:
        raise ApiError(422, "backup_schema_invalid", "copied database has an invalid financial schema") from exc
    if fk_error is not None:
        raise ApiError(422, "backup_integrity_failed", "copied database has unresolved foreign key references")
    if not valid:
        raise ApiError(422, "backup_audit_invalid", "copied database audit hash chain is invalid")


def _copy_verified(source: str, destination: str, missing_code: str) -> dict:
    if not os.path.isfile(source):
        raise ApiError(404, missing_code, "source database does not exist")
    target = Path(destination).absolute()
    _require_new_destination(target)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        # Private staging on the destination filesystem. Validate the exact
        # copied image, not a prior read of a source that can change in WAL.
        with tempfile.TemporaryDirectory(prefix=".financial-recovery-", dir=target.parent) as directory:
            staged = Path(directory) / "snapshot.db"
            # A financial backup contains account and session material.
            os.close(os.open(staged, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
            src = sqlite3.connect(Path(source).resolve().as_uri() + "?mode=ro", uri=True, timeout=10)
            try:
                dst = sqlite3.connect(staged, timeout=10)
                try:
                    src.backup(dst)
                    dst.commit()
                    # Publish a self-contained database, never a main image
                    # accompanied by unpublished WAL frames.
                    mode = dst.execute("PRAGMA journal_mode=DELETE").fetchone()[0]
                    if mode.lower() != "delete":
                        raise ApiError(422, "backup_integrity_failed", "snapshot could not be made self-contained")
                    _verify_snapshot(dst)
                finally:
                    dst.close()
            finally:
                src.close()
            sha = _sha256(str(staged))
            size = staged.stat().st_size
            _require_new_destination(target)
            # Hard-link installation is atomic and fails on an existing
            # destination even if another process won after the preflight.
            # Never fall back to a replace or non-exclusive file copy.
            try:
                os.link(staged, target)
            except FileExistsError as exc:
                raise ApiError(409, "destination_exists", "choose a new destination") from exc
            return {"sha256": sha, "size_bytes": size, "integrity": "ok"}
    except sqlite3.DatabaseError as exc:
        raise ApiError(422, "backup_integrity_failed", "source is not a readable SQLite database") from exc
    except OSError as exc:
        raise ApiError(500, "recovery_publish_failed", "could not safely publish the verified new database") from exc


def backup_db(db_path: str, out_path: str) -> dict:
    result = _copy_verified(db_path, out_path, "database_not_found")
    return {"backup": out_path, **result, "created_at": iso_now()}


def restore_db(db_path: str, in_path: str) -> dict:
    result = _copy_verified(in_path, db_path, "backup_not_found")
    return {"restored": db_path, "source": in_path, **result, "restored_at": iso_now()}
