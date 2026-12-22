"""Lapisan database server produksi (SQLite, WAL)."""
from __future__ import annotations

import functools
import hashlib
import os
import re
import sqlite3
import threading
import time
from decimal import Decimal

try:  # psycopg hanya wajib di mode Postgres
    import psycopg
    from psycopg.rows import dict_row
    from psycopg_pool import ConnectionPool
except ImportError:  # server SQLite tanpa psycopg tetap jalan
    psycopg = None

DB_PATH = os.environ.get("DB_PATH", os.path.join(os.path.dirname(__file__), "app.db"))
DATABASE_URL = os.environ.get("DATABASE_URL", "")
BACKEND = ("postgres" if DATABASE_URL.startswith(("postgres://", "postgresql://"))
           else "sqlite")
if BACKEND == "postgres" and psycopg is None:
    raise RuntimeError("DATABASE_URL diisi tetapi psycopg belum terpasang: "
                       "pasang requirements.txt (pip install -r requirements.txt)")
DB_SCHEMA = os.environ.get("DB_SCHEMA", "qris")
if not re.fullmatch(r"[a-z_][a-z0-9_]{0,62}", DB_SCHEMA):
    raise ValueError(f"DB_SCHEMA tidak valid: {DB_SCHEMA!r}")
if DB_SCHEMA == "public" or DB_SCHEMA.startswith("pg_") or DB_SCHEMA == "information_schema":
    raise ValueError(f"DB_SCHEMA tidak boleh {DB_SCHEMA!r}: pakai skema khusus aplikasi (mis. qris)")
_local = threading.local()
_pool = None
_pool_lock = threading.Lock()

IntegrityError: tuple = ((sqlite3.IntegrityError,) if psycopg is None else
                         (sqlite3.IntegrityError, psycopg.errors.IntegrityError))

SCHEMA = """
CREATE TABLE IF NOT EXISTS merchants (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL, api_key TEXT UNIQUE NOT NULL,
  api_key_hash TEXT DEFAULT '', api_key_prefix TEXT DEFAULT '',
  api_key_last4 TEXT DEFAULT '', api_key_prev_hash TEXT DEFAULT '',
  api_key_prev_expires INTEGER, api_key_last_used_at INTEGER,
  webhook_url TEXT, webhook_secret TEXT, created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
  token TEXT PRIMARY KEY, merchant_id TEXT NOT NULL, csrf TEXT NOT NULL,
  created_at INTEGER NOT NULL, expires_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS qris_accounts (
  id TEXT PRIMARY KEY, merchant_id TEXT NOT NULL, label TEXT NOT NULL,
  provider TEXT DEFAULT '', static_payload TEXT NOT NULL,
  usable INTEGER DEFAULT 1, created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS pair_codes (
  code TEXT PRIMARY KEY, merchant_id TEXT NOT NULL,
  expires_at INTEGER NOT NULL, used_by TEXT);
CREATE TABLE IF NOT EXISTS devices (
  id TEXT PRIMARY KEY, merchant_id TEXT NOT NULL, name TEXT,
  secret BLOB NOT NULL, device_hash TEXT, app_version TEXT,
  paired_at INTEGER NOT NULL, last_seen_at INTEGER,
  last_heartbeat TEXT, revoked INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS seen_signatures (
  device_id TEXT NOT NULL, signature TEXT NOT NULL,
  seen_at INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (device_id, signature));
CREATE TABLE IF NOT EXISTS invoices (
  id TEXT PRIMARY KEY, merchant_id TEXT NOT NULL, qris_id TEXT,
  amount INTEGER NOT NULL, unique_code INTEGER NOT NULL,
  payable INTEGER NOT NULL, description TEXT DEFAULT '',
  status TEXT NOT NULL DEFAULT 'pending', created_at INTEGER NOT NULL,
  expires_at INTEGER NOT NULL, paid_event_id TEXT, paid_at INTEGER);
CREATE INDEX IF NOT EXISTS idx_invoices_match
  ON invoices (merchant_id, payable, status);
CREATE TABLE IF NOT EXISTS events (
  id TEXT PRIMARY KEY, device_id TEXT, merchant_id TEXT NOT NULL,
  pkg TEXT, title TEXT, text TEXT, big_text TEXT, sub_text TEXT,
  lines TEXT, group_summary INTEGER DEFAULT 0, posted_at INTEGER,
  received_at INTEGER NOT NULL, amount INTEGER, outcome TEXT,
  invoice_id TEXT);
CREATE INDEX IF NOT EXISTS idx_events_merchant
  ON events (merchant_id, received_at DESC);
CREATE TABLE IF NOT EXISTS webhook_deliveries (
  id TEXT PRIMARY KEY, merchant_id TEXT NOT NULL, invoice_id TEXT,
  event_type TEXT NOT NULL, url TEXT NOT NULL, payload TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending', status_code INTEGER DEFAULT 0,
  attempts INTEGER DEFAULT 0, next_retry_at INTEGER NOT NULL,
  created_at INTEGER NOT NULL, delivered_at INTEGER);
CREATE INDEX IF NOT EXISTS idx_webhooks_due
  ON webhook_deliveries (status, next_retry_at);
CREATE TABLE IF NOT EXISTS idempotency_keys (
  merchant_id TEXT NOT NULL, key TEXT NOT NULL,
  request_hash TEXT NOT NULL, response_status INTEGER NOT NULL,
  response_body TEXT NOT NULL, created_at INTEGER NOT NULL,
  PRIMARY KEY (merchant_id, key));
CREATE TABLE IF NOT EXISTS api_keys (
  id TEXT PRIMARY KEY, merchant_id TEXT NOT NULL, name TEXT DEFAULT '',
  key TEXT UNIQUE NOT NULL,
  key_hash TEXT DEFAULT '', key_prefix TEXT DEFAULT '',
  key_last4 TEXT DEFAULT '', last_used_at INTEGER, expires_at INTEGER,
  scopes TEXT NOT NULL DEFAULT 'invoices:read,invoices:write,events:read',
  mode TEXT NOT NULL DEFAULT 'live', qris_ids TEXT DEFAULT '',
  created_at INTEGER NOT NULL, revoked INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS webhook_endpoints (
  id TEXT PRIMARY KEY, merchant_id TEXT NOT NULL, url TEXT NOT NULL,
  secret TEXT NOT NULL, secret_prev TEXT, secret_prev_expires INTEGER,
  events TEXT NOT NULL DEFAULT '*', created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS api_events (
  id TEXT PRIMARY KEY, merchant_id TEXT NOT NULL, type TEXT NOT NULL,
  livemode INTEGER DEFAULT 1, data TEXT NOT NULL, created_at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS idx_api_events
  ON api_events (merchant_id, created_at, id);
CREATE TABLE IF NOT EXISTS payment_links (
  id TEXT PRIMARY KEY, merchant_id TEXT NOT NULL, slug TEXT UNIQUE NOT NULL,
  title TEXT NOT NULL, description TEXT DEFAULT '',
  fixed_amount INTEGER, active INTEGER DEFAULT 1,
  created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS parser_templates (
  merchant_id TEXT NOT NULL, pkg TEXT NOT NULL, pattern TEXT NOT NULL,
  updated_at INTEGER NOT NULL, PRIMARY KEY (merchant_id, pkg));
CREATE TABLE IF NOT EXISTS contact_messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
  email TEXT NOT NULL, message TEXT NOT NULL, created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS rate_hits (key TEXT NOT NULL, hit_at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS idx_rate_hits ON rate_hits (key, hit_at);
"""

MIGRATIONS = [
    "ALTER TABLE invoices ADD COLUMN reference_id TEXT DEFAULT ''",
    "ALTER TABLE invoices ADD COLUMN livemode INTEGER DEFAULT 1",
    "ALTER TABLE qris_accounts ADD COLUMN nmid TEXT DEFAULT ''",
    "ALTER TABLE devices ADD COLUMN online_state INTEGER DEFAULT 0",
    "ALTER TABLE webhook_deliveries ADD COLUMN endpoint_id TEXT",
    "ALTER TABLE webhook_deliveries ADD COLUMN error TEXT DEFAULT ''",
    "ALTER TABLE merchants ADD COLUMN telegram_bot_token TEXT DEFAULT ''",
    "ALTER TABLE merchants ADD COLUMN telegram_chat_id TEXT DEFAULT ''",
    "ALTER TABLE merchants ADD COLUMN discord_webhook_url TEXT DEFAULT ''",
    "ALTER TABLE merchants ADD COLUMN slack_webhook_url TEXT DEFAULT ''",
    "ALTER TABLE merchants ADD COLUMN brand_color TEXT DEFAULT '#1d4ed8'",
    "ALTER TABLE merchants ADD COLUMN brand_logo TEXT DEFAULT ''",
    "ALTER TABLE merchants ADD COLUMN qris_strategy TEXT DEFAULT 'first'",
    "ALTER TABLE merchants ADD COLUMN last_qris_id TEXT",
    "ALTER TABLE merchants ADD COLUMN extra_packages TEXT DEFAULT ''",
    # API key ter-hash (standar enterprise): plaintext tidak lagi disimpan.
    # Kolom lama api_key/key (UNIQUE NOT NULL) dipertahankan sebagai
    # placeholder unik "hashed:<id>" agar skema lama tetap sah.
    "ALTER TABLE merchants ADD COLUMN api_key_hash TEXT DEFAULT ''",
    "ALTER TABLE merchants ADD COLUMN api_key_prefix TEXT DEFAULT ''",
    "ALTER TABLE merchants ADD COLUMN api_key_last4 TEXT DEFAULT ''",
    "ALTER TABLE merchants ADD COLUMN api_key_prev_hash TEXT DEFAULT ''",
    "ALTER TABLE merchants ADD COLUMN api_key_prev_expires INTEGER",
    "ALTER TABLE merchants ADD COLUMN api_key_last_used_at INTEGER",
    "ALTER TABLE api_keys ADD COLUMN key_hash TEXT DEFAULT ''",
    "ALTER TABLE api_keys ADD COLUMN key_prefix TEXT DEFAULT ''",
    "ALTER TABLE api_keys ADD COLUMN key_last4 TEXT DEFAULT ''",
    "ALTER TABLE api_keys ADD COLUMN last_used_at INTEGER",
    "ALTER TABLE api_keys ADD COLUMN expires_at INTEGER",
    # Waktu tanda tangan HMAC pertama terlihat, untuk retensi
    # anti-replay (sapuan berkala di maintenance.py).
    "ALTER TABLE seen_signatures ADD COLUMN seen_at INTEGER NOT NULL DEFAULT 0",
]


def api_key_parts(key: str) -> tuple[str, str]:
    """(prefix, 4 karakter terakhir) untuk identifikasi key tanpa
    membuka nilai penuhnya, mis. ("qris_", "a1b2")."""
    prefix = "qris_test_" if key.startswith("qris_test_") else "qris_"
    return prefix, key[-4:]


def hash_api_key(key: str) -> str:
    """SHA-256 hex dari API key penuh. Token entropi tinggi (192–256
    bit) tidak butuh KDF lambat; hash ini yang disimpan & dicari."""
    return hashlib.sha256(key.encode()).hexdigest()


def _migrate_api_key_hashes(c: sqlite3.Connection) -> None:
    """Hash-kan API key plaintext lama (idempoten, aman untuk DB
    produksi): key lama tetap bisa dipakai karena hash-nya dihitung
    dari nilai yang sama, lalu kolom plaintext diganti placeholder
    unik "hashed:<id>" (kolom lama UNIQUE NOT NULL sehingga tidak bisa
    dikosongkan). Baris yang sudah ter-hash tidak disentuh."""
    rows = c.execute(
        "SELECT id, key FROM api_keys WHERE (key_hash IS NULL OR key_hash='') "
        "AND key LIKE 'qris_%'").fetchall()
    for r in rows:
        prefix, last4 = api_key_parts(r["key"])
        c.execute(
            "UPDATE api_keys SET key_hash=?, key_prefix=?, key_last4=?, "
            "key=? WHERE id=?",
            (hash_api_key(r["key"]), prefix, last4, "hashed:" + r["id"],
             r["id"]))
    rows = c.execute(
        "SELECT id, api_key FROM merchants "
        "WHERE (api_key_hash IS NULL OR api_key_hash='') "
        "AND api_key LIKE 'qris_%'").fetchall()
    for r in rows:
        prefix, last4 = api_key_parts(r["api_key"])
        c.execute(
            "UPDATE merchants SET api_key_hash=?, api_key_prefix=?, "
            "api_key_last4=?, api_key=? WHERE id=?",
            (hash_api_key(r["api_key"]), prefix, last4,
             "hashed:" + r["id"], r["id"]))
    c.execute("CREATE INDEX IF NOT EXISTS idx_api_keys_key_hash "
              "ON api_keys (key_hash)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_merchants_api_key_hash "
              "ON merchants (api_key_hash)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_merchants_api_key_prev_hash "
              "ON merchants (api_key_prev_hash)")


def _migrate_pending_payable_index(c: sqlite3.Connection) -> None:
    """Indeks unik parsial: satu merchant tidak boleh punya dua invoice
    pending dengan payable sama (kode unik tabrakan saat pembuatan
    bersamaan bisa melunasi tagihan yang salah).

    Dibuat di langkah migrasi ter-guard, BUKAN di SCHEMA: DB lama bisa
    saja sudah menyimpan payable pending duplikat, dan CREATE UNIQUE
    INDEX atas data seperti itu gagal — kegagalan itu tidak boleh
    membuat server gagal start. Bila gagal, server jalan dengan
    perilaku lama (retry di create_invoice tetap membantu) dan
    peringatan dicatat ke log server. DB baru melewati jalur yang
    sama: tabel masih kosong sehingga indeks selalu berhasil dibuat.
    """
    try:
        c.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS "
            "idx_invoices_pending_payable_unique "
            "ON invoices (merchant_id, payable) WHERE status='pending'")
    except sqlite3.IntegrityError as e:
        print("PERINGATAN: indeks unik payable pending tidak dibuat "
              f"(ada payable duplikat lama?): {e}", flush=True)
    except sqlite3.OperationalError as e:
        print("PERINGATAN: indeks unik payable pending tidak dibuat: "
              f"{e}", flush=True)


def _migrate_seen_signatures_time(c: sqlite3.Connection) -> None:
    """Isi seen_at untuk baris seen_signatures lama (idempoten).

    Baris lama diisi waktu migrasi (sekarang), BUKAN 0: dengan 0,
    sapuan retensi pertama akan langsung menghapus semua tanda
    tangan lama dan membuka celah replay untuk request lama yang
    masih dalam jendela timestamp. Dengan waktu migrasi, anti-replay
    lama tetap berlaku penuh selama masa retensi pertama."""
    c.execute("UPDATE seen_signatures SET seen_at=? WHERE seen_at=0",
              (now_ms(),))


def now_ms() -> int:
    return int(time.time() * 1000)


WIB_OFFSET_MS = 7 * 3600 * 1000  # WIB = UTC+7, zona waktu tampilan UI


def day_start_wib_ms(now: int | None = None) -> int:
    """Epoch ms tengah malam WIB pada hari (WIB) yang memuat `now`.

    Semua waktu yang ditampilkan UI memakai WIB, jadi batas "hari ini"
    untuk statistik juga harus tengah malam WIB — bukan UTC (yang
    bergeser 7 jam: pembayaran 00.00–07.00 WIB terhitung kemarin).
    """
    if now is None:
        now = now_ms()
    return ((now + WIB_OFFSET_MS) // 86_400_000) * 86_400_000 - WIB_OFFSET_MS


def conn():
    if BACKEND == "postgres":
        c = getattr(_local, "pg", None)
        if c is None:
            c = _local.pg = PgConn(_get_pool().getconn())
        return c
    c = getattr(_local, "conn", None)
    if c is None:
        c = sqlite3.connect(DB_PATH, check_same_thread=False)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        # Server threaded + worker webhook menulis bersamaan; tanpa
        # busy_timeout, penulis kedua langsung gagal "database is locked".
        c.execute("PRAGMA busy_timeout=5000")
        c.execute("PRAGMA foreign_keys=ON")
        c.executescript(SCHEMA)
        for stmt in MIGRATIONS:
            try:
                c.execute(stmt)
            except sqlite3.OperationalError:
                pass  # kolom sudah ada
        _migrate_api_key_hashes(c)
        _migrate_pending_payable_index(c)
        _migrate_seen_signatures_time(c)
        c.commit()
        _local.conn = c
    return c


def init() -> None:
    """Siapkan database saat start. SQLite: buka koneksi (skema dan
    migrasi jalan di conn()). Postgres: jalankan schema_pg.sql dalam
    satu transaksi (idempoten) lalu kembalikan koneksi ke pool."""
    if BACKEND != "postgres":
        conn().close()  # seperti dulu: buka sekali untuk skema/migrasi lalu tutup
        return
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema_pg.sql")
    with open(path, encoding="utf-8") as f:
        sql = f.read().replace("{schema}", DB_SCHEMA)
    c = conn()
    try:
        c.execute(sql)
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        release()


@functools.lru_cache(maxsize=1024)
def translate_sql(sql: str) -> str:
    """SQL gaya SQLite ke psycopg: `?` jadi `%s`, `%` jadi `%%`.
    Karakter di dalam literal '...' (kutip ganda '' tetap di dalam)
    tidak dianggap placeholder."""
    out = []
    in_lit = False
    for ch in sql:
        if ch == "'":
            in_lit = not in_lit  # '' menutup lalu membuka lagi: tetap di dalam
            out.append(ch)
        elif ch == "%":
            out.append("%%")
        elif ch == "?" and not in_lit:
            out.append("%s")
        else:
            out.append(ch)
    return "".join(out)


def _row_factory(cursor):
    """Seperti dict_row, tetapi Decimal (SUM/AVG numeric) jadi int/float
    agar sama dengan SQLite."""
    make = dict_row(cursor)

    def make_row(values):
        row = make(values)
        for k, v in row.items():
            if isinstance(v, Decimal):
                row[k] = int(v) if v == v.to_integral_value() else float(v)
        return row
    return make_row


def _set_search_path(c) -> None:
    c.execute(f"SET search_path TO {DB_SCHEMA}")
    c.commit()


class PgConn:
    """Pembungkus koneksi psycopg dengan antarmuka mirip sqlite3."""

    def __init__(self, raw):
        self._raw = raw

    def execute(self, sql: str, params: tuple | list = ()):
        if not params:
            return self._raw.execute(sql)
        return self._raw.execute(
            translate_sql(sql),
            [int(p) if isinstance(p, bool) else
             p.replace("\x00", "\ufffd") if isinstance(p, str) else p
             for p in params])  # Postgres menolak NUL di TEXT; SQLite menyimpannya

    def commit(self) -> None:
        self._raw.commit()

    def rollback(self) -> None:
        self._raw.rollback()


def _get_pool():
    global _pool
    with _pool_lock:
        if _pool is None:
            _pool = ConnectionPool(
                DATABASE_URL, min_size=1,
                max_size=int(os.environ.get("DB_POOL_MAX", "10")),
                kwargs={"autocommit": False, "prepare_threshold": None,
                        "application_name": "qristrack",
                        "keepalives": 1, "keepalives_idle": 30,
                        "keepalives_interval": 10, "keepalives_count": 3,
                        "row_factory": _row_factory},
                configure=_set_search_path,
                check=ConnectionPool.check_connection, open=False)
            _pool.open()
    return _pool


def advisory_lock(c, key: str) -> None:
    """Kunci advisory tingkat transaksi per kunci (lintas proses server).
    Lepas otomatis saat commit/rollback. SQLite: satu proses, tidak perlu."""
    if BACKEND == "postgres":
        c.execute("SELECT pg_advisory_xact_lock(hashtextextended(?, 0))", (key,))


def release() -> None:
    """Akhir request: batalkan transaksi menggantung dan kembalikan
    koneksi ke pool (mode SQLite: tidak ada yang dilakukan)."""
    c = getattr(_local, "pg", None)
    if BACKEND != "postgres" or c is None:
        return
    _local.pg = None
    try:
        c.rollback()
    except Exception:  # noqa: S110 kegagalan sekunder sengaja diabaikan
        pass  # koneksi putus: pool membuangnya sendiri di putconn
    finally:
        _pool.putconn(c._raw)
