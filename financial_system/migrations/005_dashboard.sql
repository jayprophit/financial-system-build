-- 005: equity snapshots for dashboard equity curve and performance metrics
CREATE TABLE IF NOT EXISTS equity_snapshots (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  equity_minor INTEGER NOT NULL,
  cash_minor INTEGER NOT NULL,
  positions_value_minor INTEGER NOT NULL,
  source TEXT NOT NULL DEFAULT 'manual',
  created_by TEXT
);
CREATE INDEX IF NOT EXISTS idx_equity_snapshots_ts ON equity_snapshots(ts);
