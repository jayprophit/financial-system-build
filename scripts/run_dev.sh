#!/bin/sh
# Start a local dev instance with a seeded demo database.
set -e
cd "$(dirname "$0")/.."
DB="${FIN_DB:-data/financial.db}"
python3 -m financial_system seed-demo --db "$DB"
exec python3 -m financial_system serve --db "$DB" --host "${FIN_HOST:-127.0.0.1}" --port "${FIN_PORT:-8080}"
