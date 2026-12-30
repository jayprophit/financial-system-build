-- 007: blocker removal — trailing stops, pending/chain/tagged journal entries, ledger rules,
-- webhooks/outbox, notifications, provider key vault
CREATE TABLE IF NOT EXISTS orders_v3 (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  client_order_id TEXT NOT NULL UNIQUE,
  user_id INTEGER NOT NULL REFERENCES users(id),
  symbol TEXT NOT NULL,
  side TEXT NOT NULL CHECK (side IN ('buy','sell')),
  qty REAL NOT NULL CHECK (qty > 0),
  order_type TEXT NOT NULL CHECK (order_type IN ('market','limit','stop','stop_limit','trailing_stop')),
  limit_price_minor INTEGER,
  stop_price_minor INTEGER,
  time_in_force TEXT NOT NULL DEFAULT 'gtc' CHECK (time_in_force IN ('gtc','day','ioc','fok')),
  expires_at TEXT,
  triggered_at TEXT,
  trailing_pct REAL,
  trail_extreme_minor INTEGER,
  mode TEXT NOT NULL CHECK (mode IN ('research','paper','live')),
  proposed_by TEXT NOT NULL DEFAULT 'human' CHECK (proposed_by IN ('human','ai')),
  approval_ref TEXT,
  status TEXT NOT NULL CHECK (status IN ('proposed','risk_rejected','policy_rejected','accepted','filled','cancelled','rejected')),
  reason TEXT NOT NULL DEFAULT '',
  filled_price_minor INTEGER,
  filled_qty REAL,
  fee_minor INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  filled_at TEXT
);
INSERT INTO orders_v3 (id, client_order_id, user_id, symbol, side, qty, order_type, limit_price_minor, stop_price_minor,
                       time_in_force, expires_at, triggered_at, mode, proposed_by, approval_ref, status, reason,
                       filled_price_minor, filled_qty, fee_minor, created_at, filled_at)
SELECT id, client_order_id, user_id, symbol, side, qty, order_type, limit_price_minor, stop_price_minor,
       time_in_force, expires_at, triggered_at, mode, proposed_by, approval_ref, status, reason,
       filled_price_minor, filled_qty, fee_minor, created_at, filled_at FROM orders;
DROP TABLE orders;
ALTER TABLE orders_v3 RENAME TO orders;

CREATE TABLE IF NOT EXISTS journal_entries_v2 (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ref TEXT NOT NULL UNIQUE,
  description TEXT NOT NULL,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  reverses_id INTEGER REFERENCES journal_entries(id),
  reversed_by INTEGER,
  status TEXT NOT NULL DEFAULT 'posted' CHECK (status IN ('posted','reversed','pending','void')),
  expires_at TEXT,
  tags_json TEXT NOT NULL DEFAULT '[]',
  chain_id TEXT,
  chain_seq INTEGER
);
INSERT INTO journal_entries_v2 (id, ref, description, created_by, created_at, reverses_id, reversed_by, status)
SELECT id, ref, description, created_by, created_at, reverses_id, reversed_by, status FROM journal_entries;
DROP TABLE journal_entries;
ALTER TABLE journal_entries_v2 RENAME TO journal_entries;

CREATE TABLE IF NOT EXISTS ledger_rules (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  field TEXT NOT NULL CHECK (field IN ('description','account','currency')),
  op TEXT NOT NULL CHECK (op IN ('contains','equals','starts_with')),
  value TEXT NOT NULL,
  tag TEXT NOT NULL,
  enabled INTEGER NOT NULL DEFAULT 1,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS webhooks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  url TEXT NOT NULL,
  secret TEXT NOT NULL,
  events TEXT NOT NULL DEFAULT '*',
  enabled INTEGER NOT NULL DEFAULT 1,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS webhook_outbox (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  event TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','delivered','failed')),
  attempts INTEGER NOT NULL DEFAULT 0,
  last_error TEXT,
  delivered_at TEXT
);

CREATE TABLE IF NOT EXISTS notifications (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  user_email TEXT NOT NULL,
  severity TEXT NOT NULL DEFAULT 'info',
  title TEXT NOT NULL,
  body TEXT NOT NULL DEFAULT '',
  read INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS provider_keys (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  provider TEXT NOT NULL,
  version INTEGER NOT NULL,
  ciphertext TEXT NOT NULL,
  nonce TEXT NOT NULL,
  tag TEXT NOT NULL,
  active INTEGER NOT NULL DEFAULT 1,
  rotated_at TEXT NOT NULL,
  created_by TEXT NOT NULL,
  UNIQUE(provider, version)
);
