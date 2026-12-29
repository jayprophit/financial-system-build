"""SQLite database helpers. All SQL is parameterised; no string interpolation of values."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from typing import Any, Iterable, List, Optional

HERE = os.path.dirname(os.path.abspath(__file__))
MIGRATIONS = os.path.join(HERE, "migrations")

PROMOTION_STAGES = ["research", "backtest", "walk_forward", "out_of_sample", "paper", "risk_validation", "approved"]

DEFAULT_LIMITS = [
    ("global", "max_order_notional_minor", 50000, "maximum notional value of a single order (minor units)"),
    ("global", "max_daily_loss_minor", 20000, "maximum realised loss per day (minor units)"),
    ("global", "min_reserve_minor", 900, "minimum cash reserve that must remain unspent"),
    ("global", "max_open_orders", 20, "maximum simultaneous open orders"),
    ("symbol", "BTC", 100000, "maximum BTC position notional (minor units)"),
    ("symbol", "ETH", 75000, "maximum ETH position notional (minor units)"),
    ("symbol", "SPY", 150000, "maximum SPY position notional (minor units)"),
    ("symbol", "VWRL", 150000, "maximum VWRL position notional (minor units)"),
    ("symbol", "GB00B24XFJ94", 200000, "maximum UK gilt position notional (minor units)"),
    # percentage limits are stored as whole percent in value_minor with _pct keys
    ("global", "max_drawdown_pct", 15, "circuit breaker: max portfolio drawdown from peak equity (percent)"),
    ("global", "max_asset_class_pct", 60, "maximum share of equity in one asset class (percent)"),
]

DEFAULT_ACCOUNTS = [
    ("1000", "Broker Cash", "asset", "GBP"),
    ("1100", "Inventory at Cost", "asset", "GBP"),
    ("1200", "Digital Assets", "asset", "BTC"),
    ("2000", "Client Deposits", "liability", "GBP"),
    ("3000", "Opening Equity", "equity", "GBP"),
    ("3100", "Crypto Equity", "equity", "BTC"),
    ("4000", "Realised Trading Gains", "income", "GBP"),
    ("5000", "Fees and Commissions", "expense", "GBP"),
    ("5100", "Realised Trading Losses", "expense", "GBP"),
]

DEFAULT_INSTRUMENTS = [
    ("BTC", "Bitcoin", "crypto", "GBP", "Trading", 2500000),
    ("ETH", "Ether", "crypto", "GBP", "Trading", 180000),
    ("SPY", "S&P 500 ETF", "etf", "GBP", "Portfolio", 42000),
    ("VWRL", "Vanguard FTSE All-World", "etf", "GBP", "Portfolio", 9800),
    ("GB00B24XFJ94", "UK Gilt 0.5% 2029", "bond", "GBP", "Yield", 9500),
    ("GBP", "Pound Sterling Cash", "cash", "GBP", "Capital", 100),
]

DEFAULT_FX = [
    ("GBP", "USD", 1.27, "simulated"),
    ("GBP", "EUR", 1.17, "simulated"),
    ("GBP", "BTC", 0.000040, "simulated"),
]


def connect(db_path: str) -> sqlite3.Connection:
    if db_path != ":memory:":
        os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=10, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@contextmanager
def atomic_write(conn: sqlite3.Connection):
    """Serialize independent SQLite writers and nest via a local savepoint.

    A nested ledger/audit operation never commits its caller's transaction.
    The outer transaction owns the paper order, risk decision and settlement.
    """
    nested = conn.in_transaction
    if nested:
        conn.execute("SAVEPOINT financial_nested_write")
    else:
        conn.execute("BEGIN IMMEDIATE")
    try:
        yield
        if nested:
            conn.execute("RELEASE financial_nested_write")
        else:
            conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            if nested:
                conn.execute("ROLLBACK TO financial_nested_write")
                conn.execute("RELEASE financial_nested_write")
            else:
                conn.execute("ROLLBACK")
        raise


def init_db(db_path: str) -> sqlite3.Connection:
    """Apply pending migrations and seed reference data idempotently."""
    from .migrations import apply_migrations
    from .store_audit import iso_now  # local import avoids cycle

    conn = connect(db_path)
    apply_migrations(conn)
    now = iso_now()
    for code, name, atype, ccy in DEFAULT_ACCOUNTS:
        conn.execute(
            "INSERT OR IGNORE INTO accounts(code, name, type, currency, created_at) VALUES (?,?,?,?,?)",
            (code, name, atype, ccy, now),
        )
    for sym, name, aclass, ccy, engine, price in DEFAULT_INSTRUMENTS:
        conn.execute(
            "INSERT OR IGNORE INTO instruments(symbol, name, asset_class, currency, engine, base_price_minor) VALUES (?,?,?,?,?,?)",
            (sym, name, aclass, ccy, engine, price),
        )
    for base, quote, rate, src in DEFAULT_FX:
        conn.execute(
            "INSERT OR IGNORE INTO fx_rates(base, quote, rate, as_of, source) VALUES (?,?,?,?,?)",
            (base, quote, rate, now, src),
        )
    for scope, key, value, desc in DEFAULT_LIMITS:
        conn.execute(
            "INSERT OR IGNORE INTO risk_limits(scope, key, value_minor, description, updated_at, updated_by) VALUES (?,?,?,?,?,?)",
            (scope, key, value, desc, now, "system"),
        )
    for i, stage in enumerate(PROMOTION_STAGES):
        conn.execute(
            "INSERT OR IGNORE INTO promotion_gates(stage, position, completed) VALUES (?,?,0)",
            (stage, i),
        )
    for k, v in (("mode", "paper"), ("live_enabled", "false"), ("emergency_stop", "false"),
                 ("halted_reason", ""), ("live_enabled_at", ""), ("terms_version", "0.1-draft"),
                 ("peak_equity_minor", "0"), ("circuit_breaker", "false"), ("circuit_breaker_reason", "")):
        conn.execute("INSERT OR IGNORE INTO system_state(key, value) VALUES (?,?)", (k, v))
    return conn


def row_to_dict(row: Optional[sqlite3.Row]) -> Optional[dict]:
    return dict(row) if row is not None else None


def rows_to_dicts(rows: Iterable[sqlite3.Row]) -> List[dict]:
    return [dict(r) for r in rows]
