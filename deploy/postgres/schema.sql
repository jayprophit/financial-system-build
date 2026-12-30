-- Financial System Build - PostgreSQL-flavoured schema (generated, review before use)
-- from 001_init.sql
CREATE TABLE IF NOT EXISTS users (
  id BIGSERIAL PRIMARY KEY,
  email TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  salt TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('viewer','trader','admin')),
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id),
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  revoked INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS accounts (
  id BIGSERIAL PRIMARY KEY,
  code TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  type TEXT NOT NULL CHECK (type IN ('asset','liability','equity','income','expense')),
  currency TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS journal_entries (
  id BIGSERIAL PRIMARY KEY,
  ref TEXT NOT NULL UNIQUE,
  description TEXT NOT NULL,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  reverses_id INTEGER REFERENCES journal_entries(id),
  reversed_by INTEGER,
  status TEXT NOT NULL DEFAULT 'posted' CHECK (status IN ('posted','reversed'))
);

CREATE TABLE IF NOT EXISTS postings (
  id BIGSERIAL PRIMARY KEY,
  entry_id INTEGER NOT NULL REFERENCES journal_entries(id),
  account_id INTEGER NOT NULL REFERENCES accounts(id),
  direction TEXT NOT NULL CHECK (direction IN ('debit','credit')),
  amount_minor INTEGER NOT NULL CHECK (amount_minor > 0),
  currency TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_postings_entry ON postings(entry_id);
CREATE INDEX IF NOT EXISTS idx_postings_account ON postings(account_id);

CREATE TABLE IF NOT EXISTS instruments (
  symbol TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  asset_class TEXT NOT NULL,
  currency TEXT NOT NULL,
  engine TEXT NOT NULL,
  base_price_minor INTEGER NOT NULL,
  enabled INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS fx_rates (
  base TEXT NOT NULL,
  quote TEXT NOT NULL,
  rate DOUBLE PRECISION NOT NULL,
  as_of TEXT NOT NULL,
  source TEXT NOT NULL,
  PRIMARY KEY (base, quote)
);

CREATE TABLE IF NOT EXISTS orders (
  id BIGSERIAL PRIMARY KEY,
  client_order_id TEXT NOT NULL UNIQUE,
  user_id INTEGER NOT NULL REFERENCES users(id),
  symbol TEXT NOT NULL,
  side TEXT NOT NULL CHECK (side IN ('buy','sell')),
  qty DOUBLE PRECISION NOT NULL CHECK (qty > 0),
  order_type TEXT NOT NULL CHECK (order_type IN ('market','limit')),
  limit_price_minor INTEGER,
  mode TEXT NOT NULL CHECK (mode IN ('research','paper','live')),
  proposed_by TEXT NOT NULL DEFAULT 'human' CHECK (proposed_by IN ('human','ai')),
  approval_ref TEXT,
  status TEXT NOT NULL CHECK (status IN ('proposed','risk_rejected','policy_rejected','accepted','filled','cancelled','rejected')),
  reason TEXT NOT NULL DEFAULT '',
  filled_price_minor INTEGER,
  filled_qty DOUBLE PRECISION,
  fee_minor INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  filled_at TEXT
);

CREATE TABLE IF NOT EXISTS risk_limits (
  scope TEXT NOT NULL,
  key TEXT NOT NULL,
  value_minor INTEGER NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL,
  updated_by TEXT NOT NULL DEFAULT 'system',
  PRIMARY KEY (scope, key)
);

CREATE TABLE IF NOT EXISTS positions (
  symbol TEXT PRIMARY KEY,
  qty DOUBLE PRECISION NOT NULL,
  avg_cost_minor DOUBLE PRECISION NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS system_state (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS promotion_gates (
  stage TEXT PRIMARY KEY,
  position INTEGER NOT NULL,
  completed INTEGER NOT NULL DEFAULT 0,
  updated_by TEXT,
  updated_at TEXT
);

CREATE TABLE IF NOT EXISTS audit_log (
  id BIGSERIAL PRIMARY KEY,
  ts TEXT NOT NULL,
  actor TEXT NOT NULL,
  action TEXT NOT NULL,
  detail TEXT NOT NULL,
  prev_hash TEXT NOT NULL,
  hash TEXT NOT NULL
);

-- from 002_fullstack.sql
ALTER TABLE users ADD COLUMN disabled INTEGER NOT NULL DEFAULT 0;

CREATE TABLE IF NOT EXISTS positions_status (
  symbol TEXT PRIMARY KEY,
  note TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS reconciliation_runs (
  id BIGSERIAL PRIMARY KEY,
  statement_ref TEXT NOT NULL,
  source TEXT NOT NULL DEFAULT 'manual',
  lines_total INTEGER NOT NULL,
  matched INTEGER NOT NULL,
  unmatched_internal INTEGER NOT NULL,
  unmatched_external INTEGER NOT NULL,
  difference_minor INTEGER NOT NULL,
  report_json TEXT NOT NULL,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS strategies (
  id BIGSERIAL PRIMARY KEY,
  name TEXT NOT NULL UNIQUE,
  kind TEXT NOT NULL CHECK (kind IN ('dca','rebalance','grid','manual')),
  params_json TEXT NOT NULL DEFAULT '{}',
  status TEXT NOT NULL DEFAULT 'research' CHECK (status IN ('research','backtested','paper','approved','archived')),
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS strategy_stages (
  strategy_id INTEGER NOT NULL REFERENCES strategies(id),
  stage TEXT NOT NULL,
  position INTEGER NOT NULL,
  completed INTEGER NOT NULL DEFAULT 0,
  updated_by TEXT,
  updated_at TEXT,
  PRIMARY KEY (strategy_id, stage)
);

CREATE TABLE IF NOT EXISTS backtest_runs (
  id BIGSERIAL PRIMARY KEY,
  strategy_id INTEGER REFERENCES strategies(id),
  symbol TEXT NOT NULL,
  params_json TEXT NOT NULL,
  metrics_json TEXT NOT NULL,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS alerts (
  id BIGSERIAL PRIMARY KEY,
  ts TEXT NOT NULL,
  severity TEXT NOT NULL CHECK (severity IN ('info','warning','critical')),
  code TEXT NOT NULL,
  message TEXT NOT NULL,
  acknowledged INTEGER NOT NULL DEFAULT 0,
  acknowledged_by TEXT,
  acknowledged_at TEXT
);

-- from 003_risk_mfa.sql
ALTER TABLE users ADD COLUMN totp_secret TEXT;
ALTER TABLE users ADD COLUMN totp_enabled INTEGER NOT NULL DEFAULT 0;
ALTER TABLE positions ADD COLUMN stop_loss_minor INTEGER;
ALTER TABLE positions ADD COLUMN take_profit_minor INTEGER;

-- from 004_ai.sql
CREATE TABLE IF NOT EXISTS ai_models (
  id BIGSERIAL PRIMARY KEY,
  name TEXT NOT NULL,
  version INTEGER NOT NULL DEFAULT 1,
  kind TEXT NOT NULL,
  features_json TEXT NOT NULL,
  weights_json TEXT NOT NULL,
  metrics_json TEXT NOT NULL,
  seed INTEGER NOT NULL,
  data_hash TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'challenger' CHECK (status IN ('challenger','champion','archived')),
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_experiments (
  id BIGSERIAL PRIMARY KEY,
  model_id INTEGER NOT NULL REFERENCES ai_models(id),
  kind TEXT NOT NULL,
  symbol TEXT NOT NULL,
  params_json TEXT NOT NULL,
  metrics_json TEXT NOT NULL,
  seed INTEGER NOT NULL,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_proposals (
  id BIGSERIAL PRIMARY KEY,
  ts TEXT NOT NULL,
  symbol TEXT NOT NULL,
  side TEXT NOT NULL CHECK (side IN ('buy','sell')),
  qty DOUBLE PRECISION NOT NULL,
  mode TEXT NOT NULL CHECK (mode IN ('paper','live')),
  proposed_by TEXT NOT NULL DEFAULT 'ai',
  rationale TEXT NOT NULL,
  regime TEXT NOT NULL DEFAULT '',
  confidence DOUBLE PRECISION NOT NULL DEFAULT 0,
  citations_json TEXT NOT NULL DEFAULT '[]',
  risk_preview_json TEXT NOT NULL DEFAULT '{}',
  status TEXT NOT NULL DEFAULT 'proposed' CHECK (status IN ('proposed','approved','rejected','executed','failed')),
  approved_by TEXT,
  approved_at TEXT,
  order_id INTEGER,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_backtests (
  id BIGSERIAL PRIMARY KEY,
  strategy TEXT NOT NULL,
  symbol TEXT NOT NULL,
  params_json TEXT NOT NULL,
  metrics_json TEXT NOT NULL,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL
);

-- from 005_dashboard.sql
CREATE TABLE IF NOT EXISTS equity_snapshots (
  id BIGSERIAL PRIMARY KEY,
  ts TEXT NOT NULL,
  equity_minor INTEGER NOT NULL,
  cash_minor INTEGER NOT NULL,
  positions_value_minor INTEGER NOT NULL,
  source TEXT NOT NULL DEFAULT 'manual',
  created_by TEXT
);
CREATE INDEX IF NOT EXISTS idx_equity_snapshots_ts ON equity_snapshots(ts);

-- from 006_benchmark.sql
CREATE TABLE IF NOT EXISTS orders_v2 (
  id BIGSERIAL PRIMARY KEY,
  client_order_id TEXT NOT NULL UNIQUE,
  user_id INTEGER NOT NULL REFERENCES users(id),
  symbol TEXT NOT NULL,
  side TEXT NOT NULL CHECK (side IN ('buy','sell')),
  qty DOUBLE PRECISION NOT NULL CHECK (qty > 0),
  order_type TEXT NOT NULL CHECK (order_type IN ('market','limit','stop','stop_limit')),
  limit_price_minor INTEGER,
  stop_price_minor INTEGER,
  time_in_force TEXT NOT NULL DEFAULT 'gtc' CHECK (time_in_force IN ('gtc','day','ioc','fok')),
  expires_at TEXT,
  triggered_at TEXT,
  mode TEXT NOT NULL CHECK (mode IN ('research','paper','live')),
  proposed_by TEXT NOT NULL DEFAULT 'human' CHECK (proposed_by IN ('human','ai')),
  approval_ref TEXT,
  status TEXT NOT NULL CHECK (status IN ('proposed','risk_rejected','policy_rejected','accepted','filled','cancelled','rejected')),
  reason TEXT NOT NULL DEFAULT '',
  filled_price_minor INTEGER,
  filled_qty DOUBLE PRECISION,
  fee_minor INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  filled_at TEXT
);



DROP TABLE orders;
ALTER TABLE orders_v2 RENAME TO orders;

CREATE TABLE IF NOT EXISTS alert_rules (
  id BIGSERIAL PRIMARY KEY,
  name TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('price_above','price_below','drawdown_pct_above','var95_above')),
  symbol TEXT NOT NULL DEFAULT '',
  threshold DOUBLE PRECISION NOT NULL,
  enabled INTEGER NOT NULL DEFAULT 1,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  last_triggered_at TEXT
);

-- from 007_blockers.sql
ALTER TABLE orders ADD COLUMN trailing_pct DOUBLE PRECISION;
ALTER TABLE orders ADD COLUMN trail_extreme_minor INTEGER;

CREATE TABLE IF NOT EXISTS journal_entries_v2 (
  id BIGSERIAL PRIMARY KEY,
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
  id BIGSERIAL PRIMARY KEY,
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
  id BIGSERIAL PRIMARY KEY,
  url TEXT NOT NULL,
  secret TEXT NOT NULL,
  events TEXT NOT NULL DEFAULT '*',
  enabled INTEGER NOT NULL DEFAULT 1,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS webhook_outbox (
  id BIGSERIAL PRIMARY KEY,
  ts TEXT NOT NULL,
  event TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','delivered','failed')),
  attempts INTEGER NOT NULL DEFAULT 0,
  last_error TEXT,
  delivered_at TEXT
);

CREATE TABLE IF NOT EXISTS notifications (
  id BIGSERIAL PRIMARY KEY,
  ts TEXT NOT NULL,
  user_email TEXT NOT NULL,
  severity TEXT NOT NULL DEFAULT 'info',
  title TEXT NOT NULL,
  body TEXT NOT NULL DEFAULT '',
  read INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS provider_keys (
  id BIGSERIAL PRIMARY KEY,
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

