"""Export a portable knowledge/contract package for sibling repos in the ecosystem.

Run: python3 scripts/export_ecosystem_package.py
Writes: ecosystem/financial-system-build.package.json  (schema ecosystem.knowledge-package/v1)
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from financial_system import __version__ as app_version  # noqa: E402
from ekae import __version__ as engine_version, PROTOCOL_VERSION, SCHEMA_VERSION  # noqa: E402


def _read_json(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return json.load(fh)


def _read_text(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def main():
    showcase = _read_json("knowledge", "financial-system", "showcase.json")
    openapi = _read_json("financial_system", "openapi.json")
    legacy = _read_json("registries", "legacy-financial-requirements.json")
    verify_md = _read_text("knowledge", "financial-system", "verification", "verification_report.md")
    package = {
        "schema": "ecosystem.knowledge-package/v1",
        "project": "financial-system-build",
        "repo": "https://github.com/jayprophit/financial-system-build",
        "generated_at": "2026-12-30",
        "versions": {"application": app_version, "knowledge_engine": engine_version,
                     "protocol": PROTOCOL_VERSION, "knowledge_schema": SCHEMA_VERSION},
        "summary": "Full-stack financial AI system: double-entry ledger, deterministic risk/policy gates, paper + gated trading, AI Intelligence (proposes only), analytics, dashboard, verified knowledge base.",
        "capabilities": [
            "double-entry multi-currency ledger (idempotent, immutable, pending two-phase, chains, text export/import, rules, statement import)",
            "deterministic risk engine (limits, concentration, drawdown circuit breaker, protections, trailing stops)",
            "policy engine (AI proposes only, live gates, approval refs, human approval required)",
            "trading (market/limit/stop/stop-limit/trailing-stop, TIF gtc/day/ioc/fok, cancel/replace, paper fills, live refused without certified adapter)",
            "AI Intelligence (features, regime, reproducible champion/challenger models, backtests, walk-forward, proposals, retrieval with citations)",
            "analytics (bonds, options + greeks + IV, option chain + American binomial, yield curve, VaR/CVaR, Kelly/ruin, stress, FIRE + Monte Carlo, optimisers, screener, sentiment, anomaly)",
            "reports (trial balance, balance sheet, TWR performance, UK-style CGT, PDF tear sheet, CSV export, Prometheus /metrics, WebSocket /ws)",
            "governance & security (RBAC, TOTP MFA, hash-chained audit, webhooks HMAC, key vault, backup/restore)",
            "knowledge engine (ekae: 50 registries, 40 architecture layers, 1,016 building blocks, 217 requirements, 5,899 edges)",
        ],
        "legacy_ids_preserved": showcase.get("legacy_ids_preserved", []),
        "legacy_registry_entries": [r.get("req_id") for r in legacy.get("requirements", [])],
        "knowledge": {
            "registry_counts": showcase.get("registry_counts", {}),
            "block_count": len(showcase.get("block_ids", [])),
            "requirement_count": len(showcase.get("requirement_ids", [])),
            "verification": showcase.get("verification", {}),
            "verification_report": "knowledge/financial-system/verification/verification_report.md",
            "verification_pass": "PASS" in verify_md.split("Result:")[1][:30] if "Result:" in verify_md else None,
            "coverage_report": "knowledge/financial-system/reports/coverage.md",
        },
        "api": {
            "openapi": "financial_system/openapi.json",
            "version": openapi.get("info", {}).get("version"),
            "path_count": len(openapi.get("paths", {})),
            "base": "/api/v1",
            "auth": "Authorization: Bearer <token>; roles viewer < trader < admin",
        },
        "events": {
            "realtime": "GET /ws (WebSocket): hello, order.filled, alert.created",
            "webhook_outbox": ["order.filled", "alert.created"],
            "poll": ["GET /api/v1/audit", "GET /api/v1/orders", "GET /api/v1/portfolio/snapshots"],
            "webhook_signature": "X-Financial-Signature: sha256=HMAC-SHA256(secret, body)",
        },
        "integration_rules": [
            "AI proposes only; human approval required before execution",
            "Every order passes deterministic risk then policy gates",
            "LIVE disabled by default; refused while no certified venue adapter is connected",
            "No guaranteed returns; simulated data labelled everywhere",
            "Append-only permanent IDs (FIN-…, SRC-…, BLK-…, REQ-…); never re-issue",
        ],
        "blockers_environment": [
            "PostgreSQL runtime driver (schema + exporter shipped in deploy/postgres)",
            "OCR of scanned statements (CSV/OFX/QIF import works)",
            "Real-venue live certification (signed Binance adapter stub-tested; needs live keys + owner approval)",
            "In-process multi-tenant isolation / HSM-WORM (k8s namespace-per-tenant + stdlib vault shipped)",
        ],
        "docs": ["docs/STATUS.md", "docs/ECOSYSTEM_INTEGRATION.md", "docs/AI_SYSTEM.md", "docs/SECURITY.md",
                 "docs/RUNBOOK.md", "docs/USER_GUIDE.md", "docs/DEPLOYMENT.md", "benchmarks/COMPETITIVE_BENCHMARK.md"],
    }
    out_dir = os.path.join(ROOT, "ecosystem")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "financial-system-build.package.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(package, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    print("wrote", out, "paths:", package["api"]["path_count"], "blocks:", package["knowledge"]["block_count"])


if __name__ == "__main__":
    main()
