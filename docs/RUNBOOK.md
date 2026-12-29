# Runbook

## Start / stop

```bash
python3 -m financial_system serve --db data/financial.db --host 127.0.0.1 --port 8080
# containers:
docker compose up -d          # stop: docker compose down
```

## Health checks

| Check | Command | Expected |
| --- | --- | --- |
| Liveness | `curl -s localhost:8080/api/v1/health` | `"status":"ok"`, `"live_adapter":"not-connected"` |
| Readiness | `curl -s localhost:8080/api/v1/ready` | `"ready":true`, migrations `001_init, 002_fullstack, 003_risk_mfa, 004_ai, 005_dashboard` |
| Audit chain | `GET /api/v1/audit/verify` (auth) | `"valid":true` |
| Metrics | `GET /api/v1/metrics` (auth) | counters + uptime |

## Incident: risk event or suspected runaway trading

1. Activate the emergency stop (trader or admin): `POST /api/v1/system/emergency-stop {"active": true, "reason": "..."}`. This blocks every new order immediately, moves the system out of LIVE, preserves positions/orders/audit, and raises a `critical` alert.
2. If a drawdown breach tripped the circuit breaker, investigate `GET /api/v1/risk/status` (`drawdown_pct`, `peak_equity_minor`, `circuit_breaker_reason`) and the audit trail (`risk.circuit_breaker_tripped`).
3. Export evidence: `GET /api/v1/audit?limit=500`, `GET /api/v1/orders`, `GET /api/v1/reconciliation`.
4. Reset only after review: `POST /api/v1/risk/circuit-breaker/reset {"reason": "..."}` (admin, audited).
5. Release the emergency stop only when safe: `POST /api/v1/system/emergency-stop {"active": false}` (admin, audited).

## Incident: suspected account compromise

1. Admin disables the account: `PUT /api/v1/users/{id}/disabled {"disabled": true}` — immediately revokes all sessions and blocks login.
2. Verify the audit chain: `GET /api/v1/audit/verify`. If invalid, preserve the database file as evidence.
3. Review `auth.login_failed`, `auth.role_changed`, `risk.limit_changed` events.

## Backup and restore

```bash
python3 -m financial_system backup --db data/financial.db --out backups/financial-$(date +%Y%m%d%H%M).db
python3 -m financial_system restore --db data/financial-restored.db --input backups/financial-YYYYMMDDHHMM.db
```

Both commands use SQLite's online snapshot API, verify the copied image for integrity, financial schema corresponding to the recorded supported migration prefix, foreign keys and audit hash-chain continuity, and return its SHA-256 digest. Both require a **new destination path**: existing files, links or SQLite sidecars are refused, never overwritten. A verified private staged image is published atomically without clobbering. The destination filesystem must support hard links; failures are reported without falling back to unsafe replacement. Backups may contain sensitive credentials/session data: store them privately, restrict access, and do not assume an internally valid audit chain proves authenticity.

Restore only into a new offline database path; do not point at a database in use. After restore, verify the resulting file before switching any service: start a separate local instance, check `/api/v1/health`, `/api/v1/ready`, `/api/v1/audit/verify` and inspect the recorded mode and live-disabled state. Restoring does not itself activate or connect a trading adapter; no trading execution is part of recovery qualification.

## Rolling back the live flag

`POST /api/v1/system/live-mode {"enable": false}` (admin) — or re-open any promotion gate (`POST /api/v1/system/promotion {"stage": "paper", "completed": false}`), which disables live mode automatically and is audited.

## Deployment notes

See `docs/DEPLOYMENT.md`. Run behind a TLS reverse proxy; keep the SQLite volume on encrypted storage; never bake secrets into images.
