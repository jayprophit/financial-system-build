"""Online backup and restore for the SQLite database (safe with WAL)."""

from __future__ import annotations

import hashlib
import os
import sqlite3

from .store_audit import ApiError, iso_now


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def backup_db(db_path: str, out_path: str) -> dict:
    if not os.path.exists(db_path):
        raise ApiError(404, "database_not_found", f"database '{db_path}' does not exist")
    if os.path.abspath(db_path) == os.path.abspath(out_path):
        raise ApiError(422, "invalid_backup_path", "backup path must differ from the database path")
    out_dir = os.path.dirname(os.path.abspath(out_path))
    os.makedirs(out_dir, exist_ok=True)
    src = sqlite3.connect(db_path, timeout=10)
    dst = sqlite3.connect(out_path)
    try:
        src.backup(dst)
        dst.commit()
        check = dst.execute("PRAGMA integrity_check").fetchone()[0]
    except sqlite3.DatabaseError as exc:
        raise ApiError(500, "backup_failed", f"backup failed: {exc}") from exc
    finally:
        dst.close()
        src.close()
    if check != "ok":
        raise ApiError(500, "backup_integrity_failed", f"backup integrity check failed: {check}")
    return {"backup": out_path, "sha256": _sha256(out_path), "integrity": check,
            "size_bytes": os.path.getsize(out_path), "created_at": iso_now()}


def restore_db(db_path: str, in_path: str) -> dict:
    if not os.path.exists(in_path):
        raise ApiError(404, "backup_not_found", f"backup '{in_path}' does not exist")
    try:
        check_src = sqlite3.connect(f"file:{in_path}?mode=ro", uri=True)
        try:
            result = check_src.execute("PRAGMA integrity_check").fetchone()[0]
        finally:
            check_src.close()
    except sqlite3.DatabaseError as exc:
        raise ApiError(422, "backup_integrity_failed", f"backup is not a readable SQLite database: {exc}") from exc
    if result != "ok":
        raise ApiError(422, "backup_integrity_failed", f"backup integrity check failed: {result}")
    os.makedirs(os.path.dirname(os.path.abspath(db_path)) or ".", exist_ok=True)
    src = sqlite3.connect(f"file:{in_path}?mode=ro", uri=True)
    dst = sqlite3.connect(db_path, timeout=10)
    try:
        src.backup(dst)
        dst.commit()
    finally:
        dst.close()
        src.close()
    return {"restored": db_path, "source": in_path, "sha256": _sha256(in_path), "integrity": result,
            "restored_at": iso_now()}
