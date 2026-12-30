"""CLI: python3 -m financial_system serve|init-admin|seed-demo"""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .api import App, create_admin, make_server
from .backup import backup_db, restore_db
from .auth import create_user, login
from .db import connect, init_db
from .ledger import LedgerService
from .store_audit import ApiError


def cmd_serve(args) -> int:
    App(args.db)
    server = make_server(args.db, host=args.host, port=args.port)
    print(f"Financial System Build {__version__} listening on http://{args.host}:{server.server_address[1]}")
    print("LIVE trading disabled by default; simulated market data; not a guarantee of returns.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nshutting down")
    finally:
        server.server_close()
    return 0


def cmd_init_admin(args) -> int:
    try:
        user = create_admin(args.db, args.email, args.password)
    except ApiError as exc:
        print(f"error: {exc.code}: {exc.message}", file=sys.stderr)
        return 2
    print(json.dumps(user))
    return 0


def _seed_demo_extras(conn) -> None:
    """Create a demo strategy, alert rule, snapshot and notification so every
    dashboard tab has content immediately (idempotent, simulated data only)."""
    try:
        from .portfolio import PortfolioService
        from .strategy import StrategyService
        from .alerts import create_rule, list_rules
        from .notify import notify
        PortfolioService(conn).take_snapshot("seed", "admin@example.test")
        admin_s = {"id": 1, "email": "admin@example.test", "role": "admin"}
        if not conn.execute("SELECT 1 FROM strategies WHERE name = 'btc-dca-demo'").fetchone():
            StrategyService(conn).create(admin_s, "btc-dca-demo", "dca", {"symbol": "BTC", "daily_minor": 100, "days": 90})
        if not list_rules(conn):
            create_rule(conn, admin_s, "BTC price watch", "price_above", "BTC", 100)
        if not conn.execute("SELECT 1 FROM notifications WHERE title = 'Demo data seeded'").fetchone():
            notify(conn, "admin@example.test", "Demo data seeded", "Simulated demo strategy, alert rule, snapshot and notification created.", "info")
    except Exception:  # noqa: BLE001 - demo seeding must never break the CLI
        pass


def cmd_seed_demo(args) -> int:
    conn = init_db(args.db)
    try:
        create_user(conn, "admin@example.test", "admin-pass-123", "admin")
        create_user(conn, "trader@example.test", "trader-pass-123", "trader")
        create_user(conn, "viewer@example.test", "viewer-pass-123", "viewer")
    except ApiError:
        pass  # already seeded
    session = login(conn, "admin@example.test", "admin-pass-123")
    ledger = LedgerService(conn)
    try:
        ledger.post_entry(
            "seed-opening-capital",
            "Opening client deposit: GBP 1,000 and BTC 0.01",
            [
                {"account_code": "1000", "direction": "debit", "amount_minor": 100000},
                {"account_code": "2000", "direction": "credit", "amount_minor": 100000},
                {"account_code": "1200", "direction": "debit", "amount_minor": 1000000},
                {"account_code": "3100", "direction": "credit", "amount_minor": 1000000},
            ],
            "admin@example.test",
        )
    except ApiError as exc:
        if exc.code != "reference_conflict":
            raise
    _seed_demo_extras(conn)
    print(json.dumps({"seeded": True, "db": args.db, "accounts": ["admin@example.test", "trader@example.test", "viewer@example.test"]}))
    _ = session
    conn.close()
    return 0


def cmd_backup(args) -> int:
    try:
        info = backup_db(args.db, args.out)
    except ApiError as exc:
        print(f"error: {exc.code}: {exc.message}", file=sys.stderr)
        return 2
    print(json.dumps(info))
    return 0


def cmd_restore(args) -> int:
    try:
        info = restore_db(args.db, args.input)
    except ApiError as exc:
        print(f"error: {exc.code}: {exc.message}", file=sys.stderr)
        return 2
    print(json.dumps(info))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="financial_system", description="Financial System Build (Genesis Financial Intelligence System slice)")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command", required=True)

    sp = sub.add_parser("serve", help="run the API and dashboard server")
    sp.add_argument("--db", default="data/financial.db")
    sp.add_argument("--host", default="127.0.0.1")
    sp.add_argument("--port", type=int, default=8080)
    sp.set_defaults(func=cmd_serve)

    sp = sub.add_parser("init-admin", help="create the first administrator account")
    sp.add_argument("--db", default="data/financial.db")
    sp.add_argument("--email", required=True)
    sp.add_argument("--password", required=True)
    sp.set_defaults(func=cmd_init_admin)

    sp = sub.add_parser("seed-demo", help="seed demo users, opening balance and demo strategy/rule/snapshot/notification (simulated)")
    sp.add_argument("--db", default="data/financial.db")
    sp.set_defaults(func=cmd_seed_demo)

    sp = sub.add_parser("backup", help="online backup of the SQLite database with integrity check")
    sp.add_argument("--db", default="data/financial.db")
    sp.add_argument("--out", required=True)
    sp.set_defaults(func=cmd_backup)

    sp = sub.add_parser("restore", help="restore the database from a verified backup file")
    sp.add_argument("--db", default="data/financial.db")
    sp.add_argument("--input", required=True)
    sp.set_defaults(func=cmd_restore)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
