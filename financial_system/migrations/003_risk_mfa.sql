-- 003: circuit breaker state, position protections, TOTP MFA columns
ALTER TABLE users ADD COLUMN totp_secret TEXT;
ALTER TABLE users ADD COLUMN totp_enabled INTEGER NOT NULL DEFAULT 0;
ALTER TABLE positions ADD COLUMN stop_loss_minor INTEGER;
ALTER TABLE positions ADD COLUMN take_profit_minor INTEGER;
