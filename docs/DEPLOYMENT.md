# Deployment

The service is a single Python process (standard library + SQLite) serving the REST API,
the dashboard and the OpenAPI document. State lives in one SQLite database file.

## Local

```bash
python3 scripts/run_dev.sh          # seeds demo users + opening balances, serves on 127.0.0.1:8080
```

or manually:

```bash
python3 -m financial_system init-admin --db data/financial.db --email you@example.com --password 'a-strong-password'
python3 -m financial_system serve --db data/financial.db --host 127.0.0.1 --port 8080
```

## Docker

```bash
docker build -t financial-system-build:1.0.0 .
docker run -d --name financial-system -p 127.0.0.1:8080:8080 \
  -v financial-data:/data financial-system-build:1.0.0
docker exec financial-system python3 -m financial_system init-admin \
  --db /data/financial.db --email you@example.com --password 'a-strong-password'
```

Or `docker compose up --build` (see `docker-compose.yml`). The image runs as a non-root user,
reads no secrets from the image, and writes only to the `/data` volume.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `FIN_DB` | `data/financial.db` | SQLite database path |
| `FIN_HOST` | `127.0.0.1` | bind address (`0.0.0.0` inside containers) |
| `FIN_PORT` | `8080` | listen port |

## Operations

- `GET /api/v1/health` — liveness and honest capability flags (mode, live flag, adapter state)
- `GET /api/v1/ready` — database check plus applied migrations
- `GET /api/v1/metrics` — counters (authenticated)
- `GET /api/v1/openapi.json` — OpenAPI 3.1 description
- Backups: stop writes or use SQLite online backup on the `/data/financial.db` file; restore by replacing the file.
- Migrations run automatically at start (`financial_system/migrations/*.sql`, tracked in `schema_migrations`).

## Production hardening checklist (not all done in this slice)

- [x] Parameterised SQL, input validation, request body size limit, per-token rate limits, login rate limit
- [x] Hashed passwords (PBKDF2-SHA256), hashed bearer tokens, RBAC, token revocation, account disable
- [x] Hash-chained append-only audit trail with verification endpoint
- [x] Security headers (CSP, nosniff, frame deny, referrer policy) on static assets; JSON no-store
- [x] Non-root container, read-only root filesystem in compose, no secrets in image
- [ ] TLS termination and reverse proxy (expected in front of the service)
- [x] Online SQLite backup/restore with integrity check and SHA-256 (`python3 -m financial_system backup|restore`)
- [ ] Managed PostgreSQL with point-in-time recovery (schema is portable; driver not bundled)
- [ ] External secret manager for provider keys and rotation
- [ ] Live exchange adapter — deliberately not connected; live orders are refused with `live_not_connected`
- [ ] Independent security review and regulatory sign-off
