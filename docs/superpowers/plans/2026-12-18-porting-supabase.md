# Porting Database Server qris-listener ke Supabase (Postgres) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Server qris-listener bisa memakai Supabase (Postgres) sebagai database lewat `DATABASE_URL`, dengan perilaku pembayaran yang identik dan SQLite tetap tersedia sebagai cadangan.

**Architecture:** `db.py` menjadi lapisan dua backend. Tanpa `DATABASE_URL` semuanya tetap SQLite seperti sekarang; dengan `DATABASE_URL` server memakai psycopg 3 + connection pool, dan pembungkus koneksi menerjemahkan placeholder `?` sehingga 178 pemanggilan SQL yang ada tidak perlu ditulis ulang satu per satu. Tabel Postgres tinggal di skema khusus `qris` (bukan `public`) supaya tidak terbuka lewat Data API Supabase. Server tetap proses yang menyala terus (laptop sekarang, VPS nanti); pindah ke Vercel adalah rencana terpisah.

**Tech Stack:** Python 3.12 stdlib (`http.server`, `sqlite3`), psycopg 3.2 (`psycopg[binary]`), psycopg-pool 3.2, Supabase Postgres (region Singapore), PostgreSQL 18 lokal (`C:\Program Files\PostgreSQL\18`) untuk tes.

**Spec:** Tidak ada dokumen spec terpisah. Keputusan desain dicatat di bagian "Keputusan Desain" di bawah; sumbernya percakapan 18 Des 2026 (pengguna memilih porting ke Supabase setelah dijelaskan risikonya).

## Global Constraints

- Python 3.12. Dependensi baru hanya `psycopg[binary]>=3.2,<3.3` dan `psycopg-pool>=3.2,<3.3`, dipasang di venv `C:\MY FOLDER\QRIS-TRACKING\.venv` (bukan user site: semua tes dijalankan dengan `python -I`, yang mengabaikan user site).
- Tanpa `DATABASE_URL`, perilaku server harus identik dengan sekarang. Patokan tes SQLite: `test_e2e.py` 169 OK, `test_api_v2.py` 44 OK, `test_superior.py` 91 OK, `test_parity.py` 24 OK + 1 gagal lama ("SDK Node bekerja", path Windows).
- Semua kolom `INTEGER` SQLite menjadi `BIGINT` di Postgres (waktu epoch ms dan nominal sampai `999_999_999_999_999`). `BLOB` menjadi `BYTEA`.
- Skema Postgres bernama dari env `DB_SCHEMA`, bawaan `qris`. Tidak ada tabel aplikasi di skema `public`.
- Koneksi Supabase: Session pooler (port 5432, IPv4), `sslmode=require`, role khusus `qris_app` (bukan `postgres`).
- `DATABASE_URL` tidak pernah di-commit. Disimpan di `C:\MY FOLDER\QRIS-TRACKING\data\database-url.txt` (folder `data` di luar repo).
- Teks UI, log, dan dokumen berbahasa Indonesia, tanpa tanda em dash.
- Commit tanpa trailer `Co-Authored-By`.
- Target latensi tetap: status lunas tampil paling lama 3 detik setelah notifikasi DANA muncul di HP.

## Keputusan Desain

1. **Dua backend, satu API.** `db.conn()` tetap menjadi satu-satunya pintu. Di mode Postgres ia mengembalikan `PgConn` dengan `execute()`, `commit()`, `rollback()` yang perilakunya sama dengan `sqlite3.Connection` yang dipakai kode sekarang. Baris hasil berupa `dict` (mendukung `row["kolom"]`, `row.keys()`, `dict(row)`; akses `row[0]` hanya ada di `backup.py` yang khusus SQLite).
2. **Penerjemahan SQL di pembungkus**, bukan menulis ulang 178 kueri: `?` menjadi `%s` di luar literal string, `%` menjadi `%%`. Hanya diterapkan bila ada parameter (tanpa parameter psycopg tidak memproses `%`).
3. **Normalisasi nilai** agar sama dengan SQLite: parameter `bool` dikirim sebagai `int`; hasil `Decimal` (dari `SUM`/`AVG` atas `BIGINT`) dikembalikan sebagai `int` bila bulat, selain itu `float`.
4. **Koneksi per request.** `ThreadingHTTPServer` membuat thread baru per request, dan `db.conn()` sekarang membuka koneksi baru per thread lalu menjalankan seluruh skema dan migrasi. Untuk Supabase itu terlalu mahal. Di mode Postgres: pool (`DB_POOL_MAX`, bawaan 10), skema dijalankan sekali di `db.init()` saat start, dan setiap titik masuk thread memanggil `db.release()` di `finally`.
5. **Kunci pencocokan lintas proses.** `_event_lock` (threading) hanya berlaku dalam satu proses. Di mode Postgres `_process_event` juga mengambil `pg_advisory_xact_lock` per merchant sebagai pernyataan pertama transaksinya.
6. **Keamanan Supabase.** Skema `qris` tidak didaftarkan di Data API, RLS aktif di semua tabel tanpa policy, dan hak `anon`/`authenticated` dicabut. Tabel ini memuat hash password, secret HMAC perangkat, dan secret webhook.
7. **Backup.** Di mode Postgres `backup.maybe_backup()` tidak membuat file SQLite; backup memakai skrip `pg_dump` terjadwal plus backup bawaan Supabase.
8. **Di luar lingkup:** menjalankan server di Vercel. Itu butuh rencana sendiri: pekerja latar `webhooks.run_forever` (tiap 2 detik), long-poll 30 detik, dan state di memori (`_rate_hits`, `_poll_counts` di `http_app.py`) tidak bisa hidup di fungsi serverless.

## Review Focus

1. **Tabel terbuka lewat API Supabase.** Siapa pun yang tahu anon key tidak boleh bisa membaca `devices.secret` atau `merchants.password_hash`. Diuji di Task 9 (`check_supabase.py`).
2. **Koneksi menggantung "idle in transaction" atau pool habis** karena request baca yang tidak pernah commit, thread notifikasi, atau 5 long-poll bersamaan. Diuji di Task 3.
3. **Event yang sama dikirim bersamaan ke dua proses server** (HP mengulang saat pengiriman pertama belum selesai). Tagihan harus lunas sekali dan webhook `payment.paid` hanya satu. Diuji di Task 6.
4. **Koneksi Supabase putus di tengah jalan** (jaringan, restart pooler). Request berikutnya harus pulih tanpa restart server. Diuji di Task 3.
5. **Halaman Analitik dan statistik** memakai `SUM(status='paid')` yang tidak sah di Postgres dan agregat yang menghasilkan `Decimal`. Harus tampil 200 dengan angka benar. Diuji di Task 5.

---

## Peta File

| File | Status | Tanggung jawab |
|---|---|---|
| `server/db.py` | ubah | backend ganda, pool, `PgConn`, `translate_sql`, `init`, `release`, `advisory_lock` |
| `server/schema_pg.sql` | baru | DDL Postgres skema `{schema}`, indeks, RLS, pencabutan hak |
| `server/requirements.txt` | baru | `psycopg[binary]`, `psycopg-pool` |
| `server/main.py` | ubah | panggil `db.init()` sebelum serve |
| `server/http_app.py` | ubah | `db.release()` di `_route`, long-poll; SQL portabel (statistik, `INSERT OR IGNORE`) |
| `server/services.py` | ubah | `db.IntegrityError`, advisory lock di `_process_event` |
| `server/webhooks.py`, `server/notify.py` | ubah | `db.release()` per putaran/thread |
| `server/maintenance.py` | ubah | hapus per batch tanpa `rowid` |
| `server/security.py` | ubah | urutan operator tanpa `rowid` |
| `server/backup.py` | ubah | tidak aktif di mode Postgres |
| `server/testdb.py` | baru | helper tes lintas backend |
| `server/test_db_compat.py` | baru | tes unit + integrasi Postgres untuk lapisan db |
| `server/test_e2e.py`, `test_api_v2.py`, `test_superior.py`, `test_parity.py` | ubah | env server dan akses DB lewat `testdb` |
| `server/migrate_sqlite_to_pg.py` | baru | salin data SQLite ke Postgres + verifikasi |
| `server/check_supabase.py` | baru | pemeriksaan keamanan dan koneksi Supabase |
| `Dockerfile` | ubah | `pip install -r requirements.txt` |
| `..\start-server.ps1`, `..\scripts\backup-supabase.ps1`, `..\PANDUAN.md` | ubah/baru | jalankan dengan venv dan `DATABASE_URL`, backup, panduan |

---

### Task 0: Persiapan cabang dan lingkungan tes

**Files:**
- Create: `C:\MY FOLDER\QRIS-TRACKING\.venv\` (venv)

- [ ] **Step 1: Simpan tambalan lokal yang sudah ada ke cabang sendiri**

```powershell
cd 'C:\MY FOLDER\QRIS-TRACKING\qris-listener'
git switch -c lokal/tambalan-dana-android
git add server/amount_parser.py server/test_e2e.py server/templates.py android/app/src/main
git commit -m "fix: parser DANA ketat, listener Android 14+, kirim langsung"
git switch -c porting/supabase
git add docs/superpowers/plans/2026-12-18-porting-supabase.md
git commit -m "docs: rencana porting ke Supabase"
```

Expected: `git status --short` kosong.

- [ ] **Step 2: Buat venv dan database tes lokal**

```powershell
python -m venv 'C:\MY FOLDER\QRIS-TRACKING\.venv'
& 'C:\Program Files\PostgreSQL\18\bin\createdb.exe' -U postgres qris_test
```

Expected: `createdb` selesai tanpa pesan. `TEST_DATABASE_URL` diisi di sesi terminal saja: `postgresql://postgres:<password-lokal>@127.0.0.1:5432/qris_test`.

---

### Task 1: Fondasi backend ganda di `db.py`

**Files:**
- Create: `server/requirements.txt`
- Modify: `server/db.py`
- Test: `server/test_db_compat.py`

**Interfaces:**
- Produces:
  - `db.BACKEND: str`: `"postgres"` bila env `DATABASE_URL` diawali `postgres://` atau `postgresql://`, selain itu `"sqlite"`.
  - `db.DB_SCHEMA: str`: env `DB_SCHEMA`, bawaan `"qris"`; hanya `[a-z_][a-z0-9_]{0,62}`, selain itu `ValueError` saat import.
  - `db.translate_sql(sql: str) -> str`
  - `db.conn()`: SQLite tetap `sqlite3.Connection`; Postgres `PgConn` dengan `execute(sql: str, params: tuple | list = ()) -> psycopg.Cursor`, `commit() -> None`, `rollback() -> None`.
  - `db.release() -> None`
  - `db.IntegrityError: tuple[type[BaseException], ...]` = `(sqlite3.IntegrityError, psycopg.errors.IntegrityError)` (hanya `sqlite3.IntegrityError` bila psycopg tidak terpasang).

- [ ] **Step 1: Pasang dependensi**

`server/requirements.txt` berisi tepat dua baris `psycopg[binary]>=3.2,<3.3` dan `psycopg-pool>=3.2,<3.3`.

Run: `& 'C:\MY FOLDER\QRIS-TRACKING\.venv\Scripts\python.exe' -m pip install -r server\requirements.txt`
Expected: `Successfully installed psycopg-... psycopg-pool-...`

- [ ] **Step 2: Tulis tes yang gagal di `server/test_db_compat.py`**

Atur `os.environ["DATABASE_URL"]` (dari `TEST_DATABASE_URL`) dan `os.environ["DB_SCHEMA"]="test_compat"` sebelum `import db`, karena `db.BACKEND` dibaca saat import. Gaya sama dengan tes lain (`check(name, cond, extra="")` yang mencetak `OK`/`GAGAL`, ringkasan `Semua N pemeriksaan lolos.`). Bagian Postgres dilewati dengan cetakan `LEWATI (TEST_DATABASE_URL kosong)` bila env itu tidak ada; bila ada, tes memakai `DB_SCHEMA=test_compat` dan menghapus skema itu di akhir.

```python
check("translate: placeholder", db.translate_sql("SELECT * FROM t WHERE a=? AND b=?")
      == "SELECT * FROM t WHERE a=%s AND b=%s")
check("translate: persen di LIKE", db.translate_sql("SELECT 1 WHERE k LIKE 'qris_%' AND x=?")
      == "SELECT 1 WHERE k LIKE 'qris_%%' AND x=%s")
check("translate: tanda tanya di literal", db.translate_sql("SELECT '?', ?") == "SELECT '?', %s")
check("translate: kutip ganda di literal", db.translate_sql("SELECT 'it''s ?', ?")
      == "SELECT 'it''s ?', %s")
# --- hanya bila TEST_DATABASE_URL ada (proses ini diset DATABASE_URL=TEST_DATABASE_URL) ---
c = db.conn()
check("pg: parameter dan dict row", c.execute("SELECT ? AS a", (5,)).fetchone()["a"] == 5)
check("pg: bool jadi int", c.execute("SELECT ? + 1 AS v", (True,)).fetchone()["v"] == 2)
check("pg: SUM bulat jadi int", type(c.execute(
    "SELECT SUM(x) AS s FROM (VALUES (1::bigint),(2::bigint)) t(x)").fetchone()["s"]) is int)
check("pg: AVG pecahan jadi float", c.execute(
    "SELECT AVG(x) AS a FROM (VALUES (1::bigint),(2::bigint)) t(x)").fetchone()["a"] == 1.5)
c.execute("CREATE TEMP TABLE dup (id TEXT PRIMARY KEY)"); c.execute("INSERT INTO dup VALUES (?)", ("a",))
try:
    c.execute("INSERT INTO dup VALUES (?)", ("a",)); ok = False
except db.IntegrityError:
    c.rollback(); ok = True
check("pg: IntegrityError tertangkap lewat db.IntegrityError", ok)
c.execute("CREATE TABLE IF NOT EXISTS lepas (v BIGINT)"); c.commit()
c.execute("INSERT INTO lepas VALUES (?)", (1,)); db.release()
check("pg: release membatalkan transaksi yang belum di-commit",
      db.conn().execute("SELECT COUNT(*) AS n FROM lepas").fetchone()["n"] == 0)
```

- [ ] **Step 3: Jalankan, pastikan gagal**

Run: `& '..\..\.venv\Scripts\python.exe' -I test_db_compat.py` (dari folder `server`)
Expected: gagal dengan `AttributeError: module 'db' has no attribute 'translate_sql'`.

- [ ] **Step 4: Implementasi di `server/db.py`**

- `translate_sql`: satu lintasan karakter dengan status "di dalam literal `'...'`" (kutip ganda `''` tetap di dalam literal); hasil di-cache dengan `functools.lru_cache(maxsize=1024)`.
- `PgConn.execute`: bila `params` kosong kirim SQL apa adanya tanpa parameter; selain itu `translate_sql` dan ubah setiap `bool` menjadi `int`.
- Pool: `psycopg_pool.ConnectionPool(DATABASE_URL, min_size=1, max_size=int(os.environ.get("DB_POOL_MAX", "10")), kwargs={"autocommit": False, "prepare_threshold": None, "application_name": "qris-listener", "row_factory": _row_factory}, configure=_set_search_path, check=ConnectionPool.check_connection, open=False)`, dibuka malas saat `conn()` pertama.
- `_set_search_path(c)`: `SET search_path TO {DB_SCHEMA}` lalu commit.
- `_row_factory`: seperti `psycopg.rows.dict_row`, tetapi nilai `Decimal` menjadi `int` bila `v == v.to_integral_value()`, selain itu `float`.
- `conn()` di mode Postgres: ambil dari `_local.pg` bila ada, selain itu `pool.getconn()` dan simpan di `_local.pg`. Mode SQLite tidak berubah.
- `release()`: mode Postgres, bila `_local.pg` ada, `rollback()` lalu `pool.putconn()`, dan bersihkan `_local.pg`; mode SQLite tidak melakukan apa-apa.

- [ ] **Step 5: Jalankan tes, pastikan lolos di kedua mode**

Run: `& '..\..\.venv\Scripts\python.exe' -I test_db_compat.py` dengan dan tanpa `$env:TEST_DATABASE_URL`
Expected: `Semua N pemeriksaan lolos.` (tanpa env: hanya 4 pemeriksaan translate + `LEWATI`).

Run juga keempat tes lama tanpa `DATABASE_URL`. Expected: patokan SQLite di Global Constraints.

- [ ] **Step 6: Commit**

```powershell
git add server/requirements.txt server/db.py server/test_db_compat.py
git commit -m "feat(db): lapisan backend ganda SQLite/Postgres"
```

---

### Task 2: Skema Postgres dan `db.init()`

**Files:**
- Create: `server/schema_pg.sql`
- Modify: `server/db.py`, `server/main.py`
- Test: `server/test_db_compat.py`

**Interfaces:**
- Consumes: `db.conn()`, `db.release()`, `db.DB_SCHEMA` (Task 1).
- Produces: `db.init() -> None`: mode SQLite memanggil `conn()` seperti sekarang; mode Postgres menjalankan `schema_pg.sql` (placeholder `{schema}` diganti `DB_SCHEMA`) dalam satu transaksi, idempoten. `main.py` memanggilnya sebelum `webhooks.start()`.

- [ ] **Step 1: Tulis tes yang gagal**

```python
db.init(); db.init()  # harus idempoten
cols = lambda t: {r["column_name"]: r["data_type"] for r in db.conn().execute(
    "SELECT column_name, data_type FROM information_schema.columns "
    "WHERE table_schema=? AND table_name=?", (db.DB_SCHEMA, t)).fetchall()}
check("skema: kolom sama dengan SQLite", all(set(cols(t)) == SQLITE_COLS[t] for t in SQLITE_COLS))
check("skema: secret perangkat bytea", cols("devices")["secret"] == "bytea")
check("skema: waktu bigint", cols("invoices")["created_at"] == "bigint")
check("skema: RLS aktif di 16 tabel", db.conn().execute(
    "SELECT COUNT(*) AS n FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
    "WHERE n.nspname=? AND c.relkind='r' AND c.relrowsecurity", (db.DB_SCHEMA,)).fetchone()["n"] == 16)
check("skema: indeks unik payable pending", db.conn().execute(
    "SELECT indexdef FROM pg_indexes WHERE schemaname=? "
    "AND indexname='idx_invoices_pending_payable_unique'", (db.DB_SCHEMA,)).fetchone()["indexdef"]
      .endswith("WHERE (status = 'pending'::text)"))
# dua invoice pending dengan (merchant_id, payable) sama harus ditolak db.IntegrityError
# nominal 999_999_999_999 bisa disimpan dan dibaca kembali sebagai int
```

`SQLITE_COLS` dibangun di tes dari SQLite segar: `sqlite3.connect(":memory:")`, `executescript(db.SCHEMA)`, semua `db.MIGRATIONS`, lalu `PRAGMA table_info` per tabel.

- [ ] **Step 2: Jalankan, pastikan gagal**

Expected: `GAGAL skema: kolom sama dengan SQLite` (tabel belum ada).

- [ ] **Step 3: Tulis `server/schema_pg.sql`**

Aturan pemetaan dari `db.SCHEMA` + `db.MIGRATIONS` (semua kolom migrasi dilipat langsung ke `CREATE TABLE`, karena Postgres tidak punya data lama):
- `CREATE SCHEMA IF NOT EXISTS {schema};` lalu semua `CREATE TABLE IF NOT EXISTS {schema}.<tabel>`.
- `INTEGER` menjadi `BIGINT`, `BLOB` menjadi `BYTEA`, `TEXT` tetap, nilai `DEFAULT` disalin persis.
- `contact_messages.id` menjadi `BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY`.
- Semua indeks dari `SCHEMA` dan dari fungsi migrasi (`idx_api_keys_key_hash`, `idx_merchants_api_key_hash`, `idx_merchants_api_key_prev_hash`, `idx_invoices_pending_payable_unique ... WHERE status='pending'`).
- `ALTER TABLE {schema}.<tabel> ENABLE ROW LEVEL SECURITY;` untuk ke-16 tabel.
- Blok `DO $$ ... $$` yang, bila role `anon`/`authenticated` ada, menjalankan `REVOKE ALL ON SCHEMA {schema} FROM anon, authenticated` dan `REVOKE ALL ON ALL TABLES IN SCHEMA {schema} FROM anon, authenticated`.

- [ ] **Step 4: Implementasi `db.init()` dan panggil di `main.py`**

- [ ] **Step 5: Jalankan tes**

Expected: `Semua N pemeriksaan lolos.` di mode Postgres; mode SQLite tetap lolos.

- [ ] **Step 6: Commit**

```powershell
git add server/schema_pg.sql server/db.py server/main.py server/test_db_compat.py
git commit -m "feat(db): skema Postgres di skema khusus dengan RLS"
```

---

### Task 3: Siklus hidup koneksi di semua thread

**Files:**
- Modify: `server/http_app.py` (`Handler._route`, loop long-poll sekitar baris 1252), `server/webhooks.py` (`run_forever`), `server/notify.py` (`send_all`)
- Test: `server/test_db_compat.py`

**Interfaces:**
- Consumes: `db.release()` (Task 1), `db.init()` (Task 2).

- [ ] **Step 1: Tulis tes yang gagal**

Tes menyalakan `main.py` (mode Postgres, `PORT=8797`, `DB_POOL_MAX=4`, `DB_SCHEMA=test_compat`), mendaftar akun lewat `/register`, lalu:

```python
for _ in range(30):
    get("/dashboard")
check("koneksi: tidak ada idle in transaction", admin_query(
    "SELECT COUNT(*) AS n FROM pg_stat_activity WHERE application_name='qris-listener' "
    "AND state='idle in transaction'")[0]["n"] == 0)
check("koneksi: tidak melebihi pool", admin_query(
    "SELECT COUNT(*) AS n FROM pg_stat_activity WHERE application_name='qris-listener'")[0]["n"] <= 4 + 1)
# 5 long-poll GET /api/v2/events?wait=10 berjalan di thread, lalu satu GET /dashboard
check("koneksi: request biasa tetap dilayani saat 5 long-poll aktif", status == 200 and durasi < 2.0)
admin_query("SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            "WHERE application_name='qris-listener'")
check("koneksi: pulih setelah koneksi diputus", get("/dashboard")[0] == 200)
```

`admin_query` membuka koneksi psycopg terpisah ke `TEST_DATABASE_URL` (tanpa `application_name` aplikasi). "+1" pada batas pool adalah koneksi pekerja webhook.

- [ ] **Step 2: Jalankan, pastikan gagal**

Expected: `GAGAL koneksi: tidak ada idle in transaction` atau pool habis.

- [ ] **Step 3: Implementasi**

- `Handler._route`: bungkus isi yang sekarang dengan `try: ... finally: db.release()`.
- Long-poll: panggil `db.release()` tepat sebelum setiap `time.sleep(1)`.
- `webhooks.run_forever`: `db.release()` di `finally` setiap putaran, sebelum `_stop.wait(2)`.
- `notify.send_all`: `db.release()` di `finally`.

- [ ] **Step 4: Jalankan tes**

Expected: semua pemeriksaan koneksi `OK`; keempat tes lama di SQLite tetap pada patokan.

- [ ] **Step 5: Commit**

```powershell
git add server/http_app.py server/webhooks.py server/notify.py server/test_db_compat.py
git commit -m "feat(db): kembalikan koneksi ke pool di akhir request dan putaran pekerja"
```

---

### Task 4: Tes suite berjalan di kedua backend

**Files:**
- Create: `server/testdb.py`
- Modify: `server/test_e2e.py`, `server/test_api_v2.py`, `server/test_superior.py`, `server/test_parity.py`

**Interfaces:**
- Produces:
  - `testdb.BACKEND: str`: `"postgres"` bila env `TEST_DATABASE_URL` ada, selain itu `"sqlite"`.
  - `testdb.server_env(port: int, suite: str, db_file: str) -> dict[str, str]`: env untuk `main.py`; Postgres menambah `DATABASE_URL=TEST_DATABASE_URL` dan `DB_SCHEMA=f"test_{suite}"`, SQLite menambah `DB_PATH=db_file`.
  - `testdb.query(sql: str, params: tuple = ()) -> list[dict]` dan `testdb.execute(sql: str, params: tuple = ()) -> int` (rowcount, langsung commit): SQL bergaya `?`, berjalan di DB dan skema suite terakhir yang disiapkan `server_env` (disimpan di variabel modul `testdb.SUITE`).
  - `testdb.cleanup(suite: str) -> None`: Postgres `DROP SCHEMA test_<suite> CASCADE`, SQLite hapus berkas dan `-wal`/`-shm`.

- [ ] **Step 1: Ganti semua `sqlite3.connect(DB_FILE)` di tes dengan `testdb.query`/`testdb.execute`**

Lokasi: `test_e2e.py` 12 referensi `sqlite3` (termasuk baris 527, 655, 688), `test_superior.py` 2, `test_api_v2.py` 1. Blok regresi migrasi SQLite lama di `test_e2e.py` (sekitar baris 1025 sampai 1090, berkas `test_old.db`) dijalankan hanya bila `testdb.BACKEND == "sqlite"`; selain itu cetak `LEWATI migrasi SQLite lama (mode postgres)`.

- [ ] **Step 2: Jalankan keempat tes di SQLite**

Expected: patokan SQLite tidak berubah.

- [ ] **Step 3: Jalankan keempat tes di Postgres lokal dan catat kegagalannya**

Run (dari `server`): `$env:TEST_DATABASE_URL='postgresql://postgres:<pw>@127.0.0.1:5432/qris_test'; & '..\..\.venv\Scripts\python.exe' -I test_e2e.py`
Expected: ada yang gagal (setidaknya statistik, `INSERT OR IGNORE`, sapuan retensi). Daftar kegagalan ini menjadi masukan Task 5.

- [ ] **Step 4: Commit**

```powershell
git add server/testdb.py server/test_*.py
git commit -m "test: suite berjalan di SQLite dan Postgres"
```

---

### Task 5: SQL portabel untuk kedua backend

**Files:**
- Modify: `server/http_app.py:612`, `:622-624`, `:1091`, `:1618`; `server/maintenance.py:68-79`; `server/security.py:108`; `server/services.py:106,404,524`
- Test: `server/test_e2e.py`, `server/test_db_compat.py`

**Interfaces:**
- Consumes: `db.IntegrityError` (Task 1), `testdb` (Task 4).
- Produces: `maintenance._KEY_COLUMNS: dict[str, tuple[str, ...]]` = `{"seen_signatures": ("device_id", "signature"), "idempotency_keys": ("merchant_id", "key"), "webhook_deliveries": ("id",), "events": ("id",), "api_events": ("id",)}`.

- [ ] **Step 1: Tambah tes yang gagal**

Di `test_e2e.py`, setelah tagihan pertama lunas:

```python
status, html_text = req("GET", "/analytics")
check("analitik tampil di backend aktif", status == 200 and "%" in html_text)
```

Di `test_db_compat.py` (mode Postgres): sisipkan 3 baris `seen_signatures` dengan `seen_at` 60 hari lalu dan 1 baris sekarang, jalankan `maintenance.sweep_retention()`, lalu

```python
check("retensi: kunci komposit terhapus per batch", db.conn().execute(
    "SELECT COUNT(*) AS n FROM seen_signatures").fetchone()["n"] == 1)
```

- [ ] **Step 2: Jalankan, pastikan gagal di Postgres**

Expected: `analitik` 500 (`function sum(boolean) does not exist`), retensi gagal di `rowid`.

- [ ] **Step 3: Perbaiki SQL**

- Statistik (`http_app.py:622-623`): `SUM(status='paid')` menjadi `SUM(CASE WHEN status='paid' THEN 1 ELSE 0 END)`; begitu juga `SUM(status IN (...))`.
- `http_app.py:1091`: `INSERT OR IGNORE INTO idempotency_keys ...` menjadi `INSERT INTO idempotency_keys ... ON CONFLICT DO NOTHING` (sah di SQLite 3.24+ dan Postgres).
- `maintenance._sweep_table`: `DELETE FROM {table} WHERE ({kunci}) IN (SELECT {kunci} FROM {table} WHERE {time_col}<? {extra} LIMIT {BATCH})` dengan kunci dari `_KEY_COLUMNS`; anotasi `sqlite3.Connection` diganti tanpa tipe khusus backend.
- `security.py:108`: `ORDER BY created_at ASC, rowid ASC` menjadi `ORDER BY created_at ASC, id ASC`. Perubahan kecil yang disengaja: bila dua merchant dibuat di milidetik yang sama, operator dipilih dari id terkecil.
- `services.py` (baris 106, 404, 524): setiap `except sqlite3.IntegrityError` menjadi `except db.IntegrityError`.

- [ ] **Step 4: Jalankan keempat tes di kedua backend**

Expected: SQLite sesuai patokan; Postgres jumlah `OK` sama dengan SQLite dikurangi pemeriksaan yang dicetak `LEWATI`, tanpa `GAGAL` selain kegagalan lama "SDK Node bekerja".

- [ ] **Step 5: Commit**

```powershell
git add server/http_app.py server/maintenance.py server/security.py server/services.py server/test_e2e.py server/test_db_compat.py
git commit -m "fix(db): SQL portabel untuk SQLite dan Postgres"
```

---

### Task 6: Kunci pencocokan pembayaran lintas proses

**Files:**
- Modify: `server/db.py`, `server/services.py:466` (`_process_event`)
- Test: `server/test_db_compat.py`

**Interfaces:**
- Produces: `db.advisory_lock(c, key: str) -> None`: Postgres menjalankan `SELECT pg_advisory_xact_lock(hashtextextended(?, 0))`; SQLite tidak melakukan apa-apa. Dipanggil sebagai pernyataan pertama `_process_event` dengan `device["merchant_id"]`; `_event_lock` tetap dipertahankan.

- [ ] **Step 1: Tulis tes yang gagal (mode Postgres)**

Nyalakan dua proses `main.py` (port 8795 dan 8796) di skema yang sama. Daftar, buat QRIS uji dan perangkat, buat satu tagihan. Dari 20 thread, kirim event yang sama (`id` sama, nominal = payable) bergantian ke kedua port.

```python
q = testdb.query
check("dua proses: satu baris event", q("SELECT COUNT(*) AS n FROM events")[0]["n"] == 1)
check("dua proses: tagihan lunas sekali", q("SELECT status FROM invoices")[0]["status"] == "paid")
check("dua proses: satu webhook payment.paid", q(
    "SELECT COUNT(*) AS n FROM webhook_deliveries WHERE event_type='payment.paid'")[0]["n"] == 1)
check("dua proses: semua respons 200 dengan outcome paid", all(
    s == 200 and o == "paid" for s, o in hasil))
```

Event yang sudah tercatat mengembalikan outcome yang tersimpan (cabang `existing` di `_process_event`), jadi pengiriman ulang pun menjawab `paid`.

- [ ] **Step 2: Jalankan, pastikan gagal atau tidak stabil**

Expected: tanpa kunci lintas proses, sesekali respons 500 atau webhook ganda. Jalankan 5 kali bila lolos kebetulan.

- [ ] **Step 3: Implementasi `db.advisory_lock` dan panggil di `_process_event`**

- [ ] **Step 4: Jalankan tes 5 kali**

Expected: 5 kali `Semua N pemeriksaan lolos.`

- [ ] **Step 5: Commit**

```powershell
git add server/db.py server/services.py server/test_db_compat.py
git commit -m "fix(db): kunci advisory per merchant saat mencocokkan pembayaran"
```

---

### Task 7: Backup di mode Postgres

**Files:**
- Modify: `server/backup.py` (`maybe_backup`)
- Create: `C:\MY FOLDER\QRIS-TRACKING\scripts\backup-supabase.ps1`

**Interfaces:**
- Produces: `backup.maybe_backup()` mengembalikan `None` di mode Postgres dan mencetak sekali `backup file SQLite tidak dipakai di mode postgres; jalankan scripts\backup-supabase.ps1`.
- `backup-supabase.ps1`: baca URL dari `data\database-url.txt`, jalankan `pg_dump.exe --format=custom --schema=qris --no-owner` ke `data\backups\supabase-yyyyMMdd-HHmmss.dump`, simpan 14 berkas terbaru, keluar dengan kode `pg_dump`.

- [ ] **Step 1: Tes**

Run: skrip terhadap `qris_test` (isi `data\database-url.txt` sementara dengan URL lokal dan skema hasil Task 2), lalu `pg_restore.exe --list <berkas>`.
Expected: daftar memuat `TABLE qris invoices`. Server mode Postgres tidak membuat berkas `app-*.db` baru.

- [ ] **Step 2: Commit**

```powershell
git add server/backup.py
git commit -m "feat(backup): nonaktifkan backup SQLite di mode Postgres"
```

---

### Task 8: Alat migrasi data SQLite ke Postgres

**Files:**
- Create: `server/migrate_sqlite_to_pg.py`
- Test: `server/test_db_compat.py`

**Interfaces:**
- Consumes: `db.init()`, `db.conn()`, `db.DB_SCHEMA`.
- Produces: `main(argv: list[str]) -> int`. Pemakaian: `python -I migrate_sqlite_to_pg.py --sqlite <path> --yes` dengan `DATABASE_URL` di env. Kode keluar: `0` sukses, `2` tabel tujuan tidak kosong, `3` verifikasi tidak cocok, `4` argumen salah atau `--yes` tidak ada.

- [ ] **Step 1: Tulis tes yang gagal**

Buat SQLite sementara lewat `db.SCHEMA` + `db.MIGRATIONS`, isi minimal 1 baris di setiap tabel (termasuk `devices.secret` 32 byte acak dan `contact_messages` id 1 sampai 3), lalu panggil `main([...])`.

```python
check("migrasi: kode keluar 0", rc == 0)
check("migrasi: jumlah baris sama di 16 tabel", all(n_pg[t] == n_sqlite[t] for t in TABEL))
check("migrasi: secret perangkat identik", pg_secret == sqlite_secret)
check("migrasi: id contact_messages berikutnya 4", id_baru == 4)
check("migrasi: menolak tujuan yang sudah berisi", main([...]) == 2)
```

- [ ] **Step 2: Jalankan, pastikan gagal**

Expected: `ModuleNotFoundError: No module named 'migrate_sqlite_to_pg'`.

- [ ] **Step 3: Implementasi**

- Buka SQLite dengan `file:<path>?mode=ro`.
- Kolom yang disalin adalah irisan kolom SQLite dan Postgres, berurutan menurut primary key.
- Satu transaksi Postgres untuk semua tabel.
- Setelah selesai, jalankan `setval(pg_get_serial_sequence('<schema>.contact_messages','id'), COALESCE(MAX(id),1))`.
- Verifikasi sebelum commit: jumlah baris per tabel, `SUM(payable)` dan jumlah status `paid` di `invoices`. Bila ada yang tidak cocok, rollback dan keluar `3`.
- Cetak laporan per tabel.

- [ ] **Step 4: Jalankan tes**

Expected: semua pemeriksaan migrasi `OK`.

- [ ] **Step 5: Commit**

```powershell
git add server/migrate_sqlite_to_pg.py server/test_db_compat.py
git commit -m "feat: alat migrasi data SQLite ke Postgres dengan verifikasi"
```

---

### Task 9: Proyek Supabase dan pemeriksaan keamanan

**Files:**
- Create: `server/check_supabase.py`

**Interfaces:**
- Produces: `main() -> int` (`0` semua aman, `1` ada temuan). Membaca `DATABASE_URL`; env opsional `SUPABASE_URL` dan `SUPABASE_ANON_KEY` untuk uji Data API.

- [ ] **Step 1: Buat proyek Supabase (manual, oleh pemilik akun)**

- Region Southeast Asia (Singapore).
- Di SQL Editor, sebagai `postgres`:
  - buat role `qris_app` dengan `LOGIN` dan password acak;
  - `CREATE SCHEMA qris AUTHORIZATION qris_app`;
  - `ALTER ROLE qris_app SET search_path = qris`.
- Settings > API: pastikan `qris` tidak ada di "Exposed schemas".
- Simpan connection string Session pooler (port 5432) dengan user `qris_app.<project-ref>` (format user Supavisor; cocokkan dengan halaman Connect di dashboard Supabase) dan `?sslmode=require` ke `data\database-url.txt`.
- Periksa juga kebijakan pause proyek di paket gratis dan ketersediaan backup harian di paket yang dipilih.

- [ ] **Step 2: Tulis `check_supabase.py`**

Pemeriksaan, masing-masing dicetak `OK`/`TEMUAN`:
- `current_user` adalah `qris_app` dan `rolsuper` false;
- `has_schema_privilege('anon','qris','USAGE')` dan `has_schema_privilege('authenticated','qris','USAGE')` false;
- 16 tabel di `qris` dengan `relrowsecurity` true;
- tidak ada tabel aplikasi di `public`;
- bila `SUPABASE_URL` dan `SUPABASE_ANON_KEY` ada: `GET {SUPABASE_URL}/rest/v1/invoices?select=id` dengan header `apikey` mengembalikan status selain 200.

- [ ] **Step 3: Jalankan terhadap Supabase setelah `db.init()` pertama**

Run: `$env:DATABASE_URL = Get-Content '..\..\data\database-url.txt'; & '..\..\.venv\Scripts\python.exe' -I check_supabase.py`
Expected: semua `OK`, kode keluar 0.

- [ ] **Step 4: Jalankan `test_e2e.py` sekali terhadap Supabase**

Gunakan role `postgres` di skema sementara `test_e2e`; `testdb.cleanup` menghapusnya.
Expected: hasil sama dengan Postgres lokal. Catat durasi total sebagai gambaran latensi jaringan.

- [ ] **Step 5: Commit**

```powershell
git add server/check_supabase.py
git commit -m "feat: pemeriksaan keamanan koneksi Supabase"
```

---

### Task 10: Peralihan produksi (cutover) dan rencana mundur

**Files:**
- Modify: `C:\MY FOLDER\QRIS-TRACKING\start-server.ps1`, `qris-listener\Dockerfile`

- [ ] **Step 1: Siapkan skrip start**

- `start-server.ps1` memakai `.venv\Scripts\python.exe` dan, bila `data\database-url.txt` ada, mengisi `$env:DATABASE_URL` dari berkas itu.
- `Dockerfile` menambahkan `RUN pip install --no-cache-dir -r requirements.txt` sebelum `CMD`.

- [ ] **Step 2: Jalankan peralihan di jam sepi**

1. Hentikan server (Ctrl-C di tab server). HP menahan notifikasi di antreannya.
2. Salin `data\app.db` ke `data\backups\pra-supabase-<tanggal>.db`.
3. Jalankan `migrate_sqlite_to_pg.py --sqlite ..\..\data\app.db --yes`. Expected: kode keluar 0 dan laporan jumlah baris sama.
4. Jalankan `start-server.ps1`. Tunnel ngrok tidak berubah, jadi HP tidak perlu pairing ulang.
5. Verifikasi:
   - `/healthz` 200;
   - login dashboard;
   - tagihan lama tampil;
   - heartbeat HP masuk paling lama 3 menit (`devices.last_seen_at` bergerak);
   - `check_supabase.py` OK.
6. Tes Rp100: buat tagihan, bayar, catat waktu notifikasi DANA (`events.posted_at`), waktu diterima (`events.received_at`), dan waktu status di halaman berubah. Expected: `received_at - posted_at` di bawah 1,5 detik dan status tampil paling lama 3 detik.

- [ ] **Step 3: Kriteria dan langkah mundur**

- **Kapan mundur:** salah satu verifikasi di langkah 5 atau 6 gagal dan tidak bisa diperbaiki dalam 30 menit.
- **Cara mundur:**
  1. Hentikan server.
  2. Pindahkan `data\database-url.txt` ke `data\database-url.txt.off`.
  3. Jalankan `start-server.ps1`. Server kembali ke `app.db`, yang tidak tersentuh selama peralihan.
- **Konsekuensi:** pembayaran yang masuk selama mode Postgres hanya tercatat di Supabase. Daftarnya bisa diambil dengan `SELECT id, amount, outcome, invoice_id, received_at FROM qris.events WHERE received_at >= <waktu_mulai_peralihan_ms>`, lalu dicocokkan manual di dashboard.
- **Penyimpanan cadangan:** simpan `app.db` dan cadangan pra-Supabase minimal 30 hari.

- [ ] **Step 4: Commit**

```powershell
git add Dockerfile
git commit -m "build: pasang dependensi Postgres di image"
```

---

### Task 11: Dokumentasi

**Files:**
- Modify: `qris-listener\README.md` (bagian baru "Mode Postgres / Supabase"), `qris-listener\.env.example`, `C:\MY FOLDER\QRIS-TRACKING\PANDUAN.md`

- [ ] **Step 1: Tulis dokumentasi**

- Variabel `DATABASE_URL`, `DB_SCHEMA`, `DB_POOL_MAX`.
- Cara migrasi, backup `pg_dump`, dan langkah mundur.
- Catatan bahwa Vercel di luar lingkup dan alasannya (Keputusan Desain 8).
- `.env.example` diberi baris `DATABASE_URL=` kosong dan `DB_SCHEMA=qris`.

- [ ] **Step 2: Jalankan seluruh tes terakhir kali di kedua backend**

Expected: patokan SQLite; Postgres tanpa `GAGAL` selain kegagalan lama "SDK Node bekerja".

- [ ] **Step 3: Commit**

```powershell
git add README.md .env.example
git commit -m "docs: mode Postgres/Supabase"
```
