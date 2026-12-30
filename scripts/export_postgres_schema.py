"""Generate a PostgreSQL-flavoured DDL file from the SQLite migrations (best effort).
Run: python3 scripts/export_postgres_schema.py > deploy/postgres/schema.sql
Note: the application still runs on SQLite (stdlib). PostgreSQL requires a driver
(not bundled) and query adaptation for SQLite-specific features."""
import os, re, glob
HERE = os.path.dirname(os.path.abspath(__file__))
MIG = os.path.join(os.path.dirname(HERE), "financial_system", "migrations")
print("-- Financial System Build - PostgreSQL-flavoured schema (generated, review before use)")
for path in sorted(glob.glob(os.path.join(MIG, "*.sql"))):
    with open(path, encoding="utf-8") as fh:
        sql = fh.read()
    sql = re.sub(r"--[^\n]*", "", sql)
    sql = re.sub(r"PRAGMA[^;]+;", "", sql)
    sql = sql.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "BIGSERIAL PRIMARY KEY")
    sql = sql.replace("REAL", "DOUBLE PRECISION")
    sql = re.sub(r"INSERT INTO orders_v2[^;]+;", "", sql, flags=re.S)
    sql = sql.replace("CREATE TABLE IF NOT EXISTS", "CREATE TABLE IF NOT EXISTS")
    print(f"-- from {os.path.basename(path)}")
    print(sql.strip())
    print()
