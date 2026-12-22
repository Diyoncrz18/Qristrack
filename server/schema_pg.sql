-- Skema Postgres QRISTrack. Placeholder {schema} diganti db.init().
-- Sumber kebenaran: db.SCHEMA + db.MIGRATIONS (kolom migrasi sudah dilipat).
-- Idempoten: aman dijalankan berulang.
-- Dibuat hanya bila belum ada: CREATE SCHEMA IF NOT EXISTS tetap menuntut hak
-- CREATE pada database, padahal role qris_app tidak punya (skema dibuat pemilik akun).
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = '{schema}') THEN
    CREATE SCHEMA {schema};
  END IF;
END
$$;

CREATE TABLE IF NOT EXISTS {schema}.merchants (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL, api_key TEXT UNIQUE NOT NULL,
  api_key_hash TEXT DEFAULT '', api_key_prefix TEXT DEFAULT '',
  api_key_last4 TEXT DEFAULT '', api_key_prev_hash TEXT DEFAULT '',
  api_key_prev_expires BIGINT, api_key_last_used_at BIGINT,
  webhook_url TEXT, webhook_secret TEXT, created_at BIGINT NOT NULL,
  telegram_bot_token TEXT DEFAULT '', telegram_chat_id TEXT DEFAULT '',
  discord_webhook_url TEXT DEFAULT '', slack_webhook_url TEXT DEFAULT '',
  brand_color TEXT DEFAULT '#1d4ed8', brand_logo TEXT DEFAULT '',
  qris_strategy TEXT DEFAULT 'first', last_qris_id TEXT,
  extra_packages TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS {schema}.sessions (
  token TEXT PRIMARY KEY, merchant_id TEXT NOT NULL, csrf TEXT NOT NULL,
  created_at BIGINT NOT NULL, expires_at BIGINT NOT NULL);
CREATE TABLE IF NOT EXISTS {schema}.qris_accounts (
  id TEXT PRIMARY KEY, merchant_id TEXT NOT NULL, label TEXT NOT NULL,
  provider TEXT DEFAULT '', static_payload TEXT NOT NULL,
  usable BIGINT DEFAULT 1, created_at BIGINT NOT NULL,
  nmid TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS {schema}.pair_codes (
  code TEXT PRIMARY KEY, merchant_id TEXT NOT NULL,
  expires_at BIGINT NOT NULL, used_by TEXT);
CREATE TABLE IF NOT EXISTS {schema}.devices (
  id TEXT PRIMARY KEY, merchant_id TEXT NOT NULL, name TEXT,
  secret BYTEA NOT NULL, device_hash TEXT, app_version TEXT,
  paired_at BIGINT NOT NULL, last_seen_at BIGINT,
  last_heartbeat TEXT, revoked BIGINT DEFAULT 0,
  online_state BIGINT DEFAULT 0);
CREATE TABLE IF NOT EXISTS {schema}.seen_signatures (
  device_id TEXT NOT NULL, signature TEXT NOT NULL,
  seen_at BIGINT NOT NULL DEFAULT 0,
  PRIMARY KEY (device_id, signature));
CREATE TABLE IF NOT EXISTS {schema}.invoices (
  id TEXT PRIMARY KEY, merchant_id TEXT NOT NULL, qris_id TEXT,
  amount BIGINT NOT NULL, unique_code BIGINT NOT NULL,
  payable BIGINT NOT NULL, description TEXT DEFAULT '',
  status TEXT NOT NULL DEFAULT 'pending', created_at BIGINT NOT NULL,
  expires_at BIGINT NOT NULL, paid_event_id TEXT, paid_at BIGINT,
  reference_id TEXT DEFAULT '', livemode BIGINT DEFAULT 1);
CREATE INDEX IF NOT EXISTS idx_invoices_match
  ON {schema}.invoices (merchant_id, payable, status);
CREATE UNIQUE INDEX IF NOT EXISTS idx_invoices_pending_payable_unique
  ON {schema}.invoices (merchant_id, payable) WHERE status = 'pending';
CREATE TABLE IF NOT EXISTS {schema}.events (
  id TEXT PRIMARY KEY, device_id TEXT, merchant_id TEXT NOT NULL,
  pkg TEXT, title TEXT, text TEXT, big_text TEXT, sub_text TEXT,
  lines TEXT, group_summary BIGINT DEFAULT 0, posted_at BIGINT,
  received_at BIGINT NOT NULL, amount BIGINT, outcome TEXT,
  invoice_id TEXT);
CREATE INDEX IF NOT EXISTS idx_events_merchant
  ON {schema}.events (merchant_id, received_at DESC);
CREATE TABLE IF NOT EXISTS {schema}.webhook_deliveries (
  id TEXT PRIMARY KEY, merchant_id TEXT NOT NULL, invoice_id TEXT,
  event_type TEXT NOT NULL, url TEXT NOT NULL, payload TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending', status_code BIGINT DEFAULT 0,
  attempts BIGINT DEFAULT 0, next_retry_at BIGINT NOT NULL,
  created_at BIGINT NOT NULL, delivered_at BIGINT,
  endpoint_id TEXT, error TEXT DEFAULT '');
CREATE INDEX IF NOT EXISTS idx_webhooks_due
  ON {schema}.webhook_deliveries (status, next_retry_at);
CREATE TABLE IF NOT EXISTS {schema}.idempotency_keys (
  merchant_id TEXT NOT NULL, key TEXT NOT NULL,
  request_hash TEXT NOT NULL, response_status BIGINT NOT NULL,
  response_body TEXT NOT NULL, created_at BIGINT NOT NULL,
  PRIMARY KEY (merchant_id, key));
CREATE TABLE IF NOT EXISTS {schema}.api_keys (
  id TEXT PRIMARY KEY, merchant_id TEXT NOT NULL, name TEXT DEFAULT '',
  key TEXT UNIQUE NOT NULL,
  key_hash TEXT DEFAULT '', key_prefix TEXT DEFAULT '',
  key_last4 TEXT DEFAULT '', last_used_at BIGINT, expires_at BIGINT,
  scopes TEXT NOT NULL DEFAULT 'invoices:read,invoices:write,events:read',
  mode TEXT NOT NULL DEFAULT 'live', qris_ids TEXT DEFAULT '',
  created_at BIGINT NOT NULL, revoked BIGINT DEFAULT 0);
CREATE TABLE IF NOT EXISTS {schema}.webhook_endpoints (
  id TEXT PRIMARY KEY, merchant_id TEXT NOT NULL, url TEXT NOT NULL,
  secret TEXT NOT NULL, secret_prev TEXT, secret_prev_expires BIGINT,
  events TEXT NOT NULL DEFAULT '*', created_at BIGINT NOT NULL);
CREATE TABLE IF NOT EXISTS {schema}.api_events (
  id TEXT PRIMARY KEY, merchant_id TEXT NOT NULL, type TEXT NOT NULL,
  livemode BIGINT DEFAULT 1, data TEXT NOT NULL, created_at BIGINT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_api_events
  ON {schema}.api_events (merchant_id, created_at, id);
CREATE TABLE IF NOT EXISTS {schema}.payment_links (
  id TEXT PRIMARY KEY, merchant_id TEXT NOT NULL, slug TEXT UNIQUE NOT NULL,
  title TEXT NOT NULL, description TEXT DEFAULT '',
  fixed_amount BIGINT, active BIGINT DEFAULT 1,
  created_at BIGINT NOT NULL);
CREATE TABLE IF NOT EXISTS {schema}.parser_templates (
  merchant_id TEXT NOT NULL, pkg TEXT NOT NULL, pattern TEXT NOT NULL,
  updated_at BIGINT NOT NULL, PRIMARY KEY (merchant_id, pkg));
CREATE TABLE IF NOT EXISTS {schema}.contact_messages (
  id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, name TEXT NOT NULL,
  email TEXT NOT NULL, message TEXT NOT NULL, created_at BIGINT NOT NULL);

CREATE TABLE IF NOT EXISTS {schema}.rate_hits (key TEXT NOT NULL, hit_at BIGINT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_rate_hits ON {schema}.rate_hits (key, hit_at);
CREATE INDEX IF NOT EXISTS idx_api_keys_key_hash
  ON {schema}.api_keys (key_hash);
CREATE INDEX IF NOT EXISTS idx_merchants_api_key_hash
  ON {schema}.merchants (api_key_hash);
CREATE INDEX IF NOT EXISTS idx_merchants_api_key_prev_hash
  ON {schema}.merchants (api_key_prev_hash);

-- RLS aktif tanpa policy: hanya role pemilik (qris_app) yang bisa akses.
ALTER TABLE {schema}.merchants ENABLE ROW LEVEL SECURITY;
ALTER TABLE {schema}.sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE {schema}.qris_accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE {schema}.pair_codes ENABLE ROW LEVEL SECURITY;
ALTER TABLE {schema}.devices ENABLE ROW LEVEL SECURITY;
ALTER TABLE {schema}.seen_signatures ENABLE ROW LEVEL SECURITY;
ALTER TABLE {schema}.invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE {schema}.events ENABLE ROW LEVEL SECURITY;
ALTER TABLE {schema}.webhook_deliveries ENABLE ROW LEVEL SECURITY;
ALTER TABLE {schema}.idempotency_keys ENABLE ROW LEVEL SECURITY;
ALTER TABLE {schema}.api_keys ENABLE ROW LEVEL SECURITY;
ALTER TABLE {schema}.webhook_endpoints ENABLE ROW LEVEL SECURITY;
ALTER TABLE {schema}.api_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE {schema}.payment_links ENABLE ROW LEVEL SECURITY;
ALTER TABLE {schema}.parser_templates ENABLE ROW LEVEL SECURITY;
ALTER TABLE {schema}.contact_messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE {schema}.rate_hits ENABLE ROW LEVEL SECURITY;

-- Cabut akses role API Supabase bila ada (di Postgres biasa tidak ada).
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon')
     AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
    REVOKE ALL ON SCHEMA {schema} FROM anon, authenticated;
    REVOKE ALL ON ALL TABLES IN SCHEMA {schema} FROM anon, authenticated;
  END IF;
END
$$;
