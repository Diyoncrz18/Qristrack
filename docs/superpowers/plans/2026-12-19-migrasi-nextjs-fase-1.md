# Migrasi Next.js Fase 1: Fondasi dan Heartbeat HP

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Aplikasi Next.js di `web/` yang menjawab `/healthz`, metode tak didukung, dan heartbeat HP (`POST /v1/listener/heartbeat`) persis seperti server Python, dibuktikan oleh suite kontrak yang lolos di kedua server.

**Architecture:** Suite kontrak Python baru menjalankan server mana pun lewat sakelar `QT_SERVER_CMD` di `server/testdb.py`; server Python adalah sumber kebenaran. Next.js memakai route handler catch-all, satu transaksi Postgres per request dengan `SET LOCAL search_path`, dan modul autentikasi HMAC perangkat yang meniru `server/security.py:131-166`.

**Tech Stack:** Next.js stabil terbaru (App Router, `output: "standalone"`), TypeScript, npm, Node 24, paket `postgres` (porsager), Vitest; Python 3.12 untuk suite kontrak.

**Spec:** `docs/superpowers/specs/2026-12-19-migrasi-nextjs-design.md`

## Global Constraints

- Kontrak HTTP identik dengan server Python: status, header yang dibaca klien, field JSON, kode galat `{"code","message"}`. Byte JSON boleh beda; isi hasil parse harus sama.
- Server Python adalah sumber kebenaran. Bila pemeriksaan kontrak gagal di server Python, yang dibetulkan pemeriksaannya, bukan server Python.
- `server/` tidak diubah kecuali `server/testdb.py` dan berkas tes baru `server/test_*.py`.
- Next.js tidak pernah menjalankan DDL. Skema dibuat `server/db.py` (`db.init()`).
- Nama skema divalidasi sama dengan `server/db.py:27-31`: regex `[a-z_][a-z0-9_]{0,62}`, bukan `public`, bukan diawali `pg_`, bukan `information_schema`; bawaan `qris`.
- Kolom `BIGINT` di-parse menjadi `number` JavaScript.
- Body request dibaca mentah sekali sebagai byte (`arrayBuffer`); body listener didekode UTF-8 fatal di dalam `authDevice` dengan `ignoreBOM: true`, setelah cek jendela waktu.
- `next.config.ts`: `skipTrailingSlashRedirect: true`, `poweredByHeader: false`, `output: "standalone"`.
- Tidak memakai middleware Next.js.
- Port uji: 8788 (`contract_dasar`), 8789 (`contract_listener`). Jangan pakai 8791 (produksi) atau 8795 (pratinjau).
- Jangan menyentuh `C:\MY FOLDER\QRIS-TRACKING\data`. `DATABASE_URL` dan `TEST_DATABASE_URL` tidak pernah dicetak atau di-commit.
- Semua teks (kode, komentar, pesan commit) tanpa tanda pisah panjang (em dash). Pesan commit tanpa baris atribusi atau Co-Authored-By.
- Kerjakan di cabang `migrasi/fase-1` dalam worktree terpisah.

## Review Focus

1. Body berisi karakter non-ASCII dan baris baru: tanda tangan yang dihitung atas byte persis harus diterima (Task 3, pemeriksaan `body non-ASCII diterima`).
2. Dua request bertanda tangan sama dikirim bersamaan: tepat satu 200, satunya 401 `signature_invalid`, tidak pernah 500 (Task 3, `replay bersamaan`).
3. Stempel waktu dari masa depan lebih dari 300 detik ditolak seperti yang lampau (Task 3, `timestamp masa depan`).
4. `BIGINT` dari Postgres sampai di JSON sebagai angka, bukan string (Task 5, `bigint menjadi number`).
5. URL bergaris miring di akhir tidak dialihkan 3xx oleh framework (Task 2, `tanpa redirect garis miring`).

## Cara menjalankan suite (dipakai semua task)

Dari `server/`. `TEST_DATABASE_URL` menunjuk cluster Postgres uji lokal (`.pgtest`, port 5433) dan hanya diisi di sesi terminal.

```powershell
# server Python, SQLite
python test_contract_dasar.py
# server Python, Postgres
$env:TEST_DATABASE_URL = "<url cluster uji>"; python test_contract_dasar.py
# server Next.js (butuh Postgres dan build standalone di web/)
npm --prefix ..\web run build
$env:QT_SERVER_CMD = "node .next/standalone/server.js"; $env:QT_SERVER_CWD = "../web"; python test_contract_dasar.py
```

Setiap suite mencetak `OK <nama>` atau `GAGAL <nama>` per pemeriksaan dan berhenti di kegagalan pertama, sama dengan gaya `check(name, cond, extra="")` di `server/test_e2e.py`. Lolos berarti baris terakhir `Semua N pemeriksaan lolos.`

---

### Task 1: Sakelar server di `testdb`

**Files:**
- Modify: `server/testdb.py`
- Create: `server/test_testdb_switch.py`

**Interfaces:**
- Produces:
  - `server_cmd() -> list[str]`: `[sys.executable, "main.py"]` bila `QT_SERVER_CMD` kosong; bila diisi, `shlex.split(cmd, posix=True)` dengan elemen pertama diganti hasil `shutil.which` (supaya `node` jadi `node.exe` di Windows). Bila `shutil.which` gagal: `SystemExit("perintah server tidak ditemukan: <nama>")`.
  - `server_cwd() -> str`: `_HERE` bila `QT_SERVER_CWD` kosong; selain itu `os.path.abspath(os.path.join(_HERE, QT_SERVER_CWD))`.
  - `launch(port: int, suite: str, db_file: str = "") -> subprocess.Popen`: membuat env dengan `server_env`, lalu bila `QT_SERVER_CMD` diisi: wajib `BACKEND == "postgres"` (selain itu `SystemExit("QT_SERVER_CMD butuh TEST_DATABASE_URL")`) dan menjalankan `[sys.executable, "-c", "import db; db.init()"]` di `_HERE` dengan env yang sama (`check=True`) untuk membuat skema `test_<suite>`. Lalu `Popen(server_cmd(), cwd=server_cwd(), env=env, stdout=server_out(suite), stderr=subprocess.STDOUT)`.
  - `wait_ready(base: str, proc: subprocess.Popen, timeout: float = 90.0) -> None`: GET `base + "/healthz"` tiap 0,3 detik sampai 200. Bila `proc.poll()` tidak `None` atau waktu habis: `SystemExit("server tidak siap: lihat test_<suite>.pg.log")` (nama suite terakhir dari `SUITE`).
  - `server_env` juga mengisi `HOSTNAME="127.0.0.1"` (dibaca `server.js` standalone Next.js; diabaikan Python).

- [ ] **Step 1: Tulis tes yang gagal** di `server/test_testdb_switch.py`, gaya `check()`. Env diubah lalu `importlib.reload(testdb)` karena `URL` dan `BACKEND` dibaca saat import.

```python
os.environ.pop("QT_SERVER_CMD", None); os.environ.pop("QT_SERVER_CWD", None)
importlib.reload(testdb)
check("bawaan: python main.py", testdb.server_cmd() == [sys.executable, "main.py"])
check("bawaan: cwd folder server", testdb.server_cwd() == testdb._HERE)

os.environ["QT_SERVER_CMD"] = "node .next/standalone/server.js"
os.environ["QT_SERVER_CWD"] = "../web"
importlib.reload(testdb)
cmd = testdb.server_cmd()
check("node diselesaikan ke path penuh", os.path.basename(cmd[0]).lower() in ("node", "node.exe"))
check("argumen dipertahankan", cmd[1:] == [".next/standalone/server.js"])
check("cwd relatif ke folder server",
      testdb.server_cwd() == os.path.abspath(os.path.join(testdb._HERE, "../web")))

os.environ["QT_SERVER_CMD"] = "perintah-yang-tidak-ada-xyz"
importlib.reload(testdb)
try:
    testdb.server_cmd(); ok = False
except SystemExit as e:
    ok = "perintah server tidak ditemukan" in str(e)
check("perintah tak ada ditolak jelas", ok)

os.environ["QT_SERVER_CMD"] = "node x.js"; os.environ.pop("TEST_DATABASE_URL", None)
importlib.reload(testdb)
try:
    testdb.launch(8788, "switch"); ok = False
except SystemExit as e:
    ok = "QT_SERVER_CMD butuh TEST_DATABASE_URL" in str(e)
check("server lain wajib Postgres", ok)
check("HOSTNAME diisi", testdb.server_env(8788, "switch", "")["HOSTNAME"] == "127.0.0.1")
```

- [ ] **Step 2: Jalankan, pastikan gagal.** Run: `python test_testdb_switch.py`. Expected: `AttributeError` pada `server_cmd`.
- [ ] **Step 3: Implementasikan** keempat fungsi dan tambahan `HOSTNAME` di `server/testdb.py` sesuai Interfaces.
- [ ] **Step 4: Jalankan, pastikan lolos.** Run: `python test_testdb_switch.py`. Expected: `Semua 8 pemeriksaan lolos.` Lalu `python test_api_v2.py` (SQLite) tetap lolos, karena `server_env` berubah.
- [ ] **Step 5: Commit.** `git add server/testdb.py server/test_testdb_switch.py` lalu `git commit -m "test(kontrak): sakelar QT_SERVER_CMD di testdb"`.

### Task 2: Suite kontrak dasar (kebenaran dari Python)

**Files:**
- Create: `server/test_contract_dasar.py`

**Interfaces:**
- Consumes: `testdb.cleanup`, `testdb.launch(8788, "contract_dasar", <db>)`, `testdb.wait_ready`.
- Produces: suite yang dijalankan ulang di Task 4.

- [ ] **Step 1: Tulis suite.** Server dimatikan di blok `finally` (`proc.terminate(); proc.wait(10)`). `req(method, path, body=None, headers=None) -> (status, headers, body_bytes)` memakai `urllib.request`, menangkap `HTTPError` sebagai respons biasa, dan tidak mengikuti redirect (handler `HTTPRedirectHandler` diganti yang mengembalikan `None`). `err(body) -> (code, message)`. Diperbarui 2026-12-21 agar sama dengan suite. 13 pemeriksaan, berurutan:
  - `healthz 200 ok`: `GET /healthz` 200 dan body `{"ok": true}`.
  - `healthz JSON`: `Content-Type` diawali `application/json`.
  - `HEAD healthz tanpa body`: 200 dan body kosong.
  - `PUT /healthz 405`, `DELETE /api/v2/invoices 405`, `PATCH /v1/listener/heartbeat 405`: status 405, `code` `method_not_allowed`, `message` `Metode HTTP tidak didukung; gunakan GET, HEAD, atau POST.` (3 pemeriksaan).
  - `PUT /healthz Allow`, `DELETE /api/v2/invoices Allow`, `PATCH /v1/listener/heartbeat Allow`: header `Allow` = `GET, HEAD, POST, OPTIONS` (3 pemeriksaan).
  - `OPTIONS 204`: `OPTIONS /api/v2/invoices` 204 dengan `Allow` = `GET, HEAD, POST, OPTIONS`.
  - `garis miring akhir: 401 device_unknown`: `POST /v1/listener/heartbeat/` tanpa header: 401 dan `err` = (`device_unknown`, `device_unknown`); tidak ada redirect.
  - `POST /healthz 200`: `POST /healthz` dengan body `{}`: 200 dan `{"ok": true}`.
  - `POST /healthz besar 413`: `POST /healthz` dengan `Content-Length: 70000` tanpa body (lewat `http.client`): 413 dan `err` = (`body_too_large`, `body_too_large`).

- [ ] **Step 2: Jalankan di Python, SQLite dan Postgres.** Expected keduanya: `Semua 13 pemeriksaan lolos.` Bila ada yang gagal, sesuaikan pemeriksaannya dengan perilaku Python, lalu catat perubahannya di pesan commit.
- [ ] **Step 3: Commit.** `git commit -m "test(kontrak): suite dasar healthz dan metode"`.

### Task 3: Suite kontrak heartbeat HP (kebenaran dari Python)

**Files:**
- Create: `server/test_contract_listener.py`

**Interfaces:**
- Consumes: `testdb.launch(8789, "contract_listener", <db>)`, `testdb.wait_ready`, `testdb.execute`, `testdb.query`.
- Produces: suite yang dijalankan ulang di Task 8; helper `signed(path, body, ts=None, secret=SECRET, device="d_kontrak") -> dict` (header `X-KQ-Device`, `X-KQ-Timestamp`, `X-KQ-Signature` = hex HMAC-SHA256 atas `f"{ts}\nPOST\n{path}\n{body}"`).

- [ ] **Step 1: Tulis suite.** Setelah server siap, isi data langsung lewat `testdb.execute` (`SECRET = b"k" * 32`, `now` dalam ms). Diperbarui 2026-12-21 agar sama dengan suite. Data:
  - `merchants`: `m_kontrak` (`name='Kontrak'`, `email='kontrak@contoh.test'`, `password_hash='x'`, `api_key='k_kontrak'`, `webhook_url='http://127.0.0.1:9/hook'`) dan `m_fan` (`name='Fan'`, `api_key='k_fan'`, `webhook_url='http://127.0.0.1:9/fallback'`), `created_at=now`.
  - `qris_accounts`: `id='qr_kontrak'`, `merchant_id='m_kontrak'`, `label='Toko Uji'`, `provider='dana'`, `static_payload='000201'`, `usable=1`, `created_at=now`.
  - `devices` (`secret=SECRET`, `paired_at=now`, `last_seen_at=NULL`, `online_state=0`): `d_kontrak` (`HP Uji`, `m_kontrak`, `revoked=0`), `d_cabut` (`HP Cabut`, `m_kontrak`, `revoked=1`), `d_fan` (`HP Fan`, `m_fan`, `revoked=0`).
  - `webhook_endpoints` milik `m_fan`: `ep_semua` (`events='*'`), `ep_bayar` (`payment.paid`), `ep_trim` (`' payment.paid, device.online'`), `url=http://127.0.0.1:9/<id>`, `secret='whsec_x'`.

  Helper: `signed(path, body, ts=None, secret=SECRET, device="d_kontrak") -> dict` (header `X-KQ-Device`, `X-KQ-Timestamp`, `X-KQ-Signature` = hex HMAC-SHA256 atas `f"{ts}\nPOST\n{path}\n{body}"`), `post(path, body, headers)`, `err(body) -> (code, message)`. `HB = "/v1/listener/heartbeat"`. Setiap request memakai tanda tangan baru (`ts` sekarang) kecuali disebut lain. 31 pemeriksaan, berurutan:
  - `heartbeat sah 200`: body `{"battery":80}` bertanda tangan sah: 200.
  - `config heartbeatSeconds`: `config.heartbeatSeconds == 180`.
  - `config qris`: `config.qris == [{"id": "qr_kontrak", "label": "Toko Uji", "provider": "dana"}]`.
  - `config accountQris`: `config.accountQris[0].usable is True`.
  - `config paket DANA`: `"id.dana"` ada di `config.packages`.
  - `config sisa`: `config.minAppVersion == ""` dan `config.announcement is None`.
  - `sleeping false`: `sleeping is False`.
  - `last_heartbeat = body`: `devices.last_heartbeat` `d_kontrak` sama dengan body.
  - `online_state 1`: `online_state == 1` dan `last_seen_at` terisi.
  - `satu event device.online`: `api_events` `m_kontrak` hanya `["device.online"]`.
  - `amplop event`: `id` berawalan `evt_`, `livemode is True`, `data == {"device": {"id": "d_kontrak", "name": "HP Uji", "online": True}}`, `created_at` cocok `\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ`.
  - `webhook diantrekan`: satu `webhook_deliveries` `m_kontrak`: `event_type` `device.online`, `url` `http://127.0.0.1:9/hook`, `payload.type` `device.online`.
  - `rahasia salah`: 401, `err` = (`signature_invalid`, `signature_invalid`).
  - `timestamp lampau`: `ts = now_s - 310`: 401, `err` = (`signature_invalid`, `timestamp di luar jendela 300 detik`).
  - `timestamp masa depan`: `ts = now_s + 310`: 401, galat yang sama.
  - `timestamp dalam jendela`: `ts = now_s - 290`: 200.
  - `timestamp bukan angka`: `ts = "abc"`: 401, `err` = (`signature_invalid`, `signature_invalid`).
  - `perangkat tak dikenal`: `device="d_tidak_ada"`: 401, `err` = (`device_unknown`, `device_unknown`).
  - `perangkat dicabut`: `device="d_cabut"`: 403, `err` = (`device_revoked`, `device_revoked`).
  - `body non-ASCII diterima`: body `'{\n  "t": "Gorengan Léon"\n}'` (UTF-8, tanda tangan atas teks itu): 200.
  - `heartbeat kedua tanpa event baru`: event `m_kontrak` tetap `["device.online"]`.
  - `heartbeat merchant kedua`: `d_fan` mengirim heartbeat: 200.
  - `merchant kedua: satu device.online`: `api_events` `m_fan` hanya `["device.online"]`.
  - `fan-out: endpoint * dan yang ber-trim, tanpa fallback`: `webhook_deliveries` `m_fan` punya `endpoint_id` `["ep_semua", "ep_trim"]` saja (bukan `ep_bayar`, bukan fallback `NULL`), semua `event_type` `device.online`.
  - `path tak dikenal`: `POST /v1/listener/tidak-ada` bertanda tangan sah: 404, `err` = (`not_found`, `not_found`).
  - `404 tetap memperbarui last_seen_at`: `last_seen_at` `d_kontrak` lebih besar dari sebelum request 404.
  - `heartbeat memicu penyegaran saudara`: `d_basi` (`m_kontrak`, `online_state=1`, `last_seen_at = now - 500000`) disisipkan, lalu heartbeat `d_kontrak`: 200.
  - `saudara basi jadi offline`: `d_basi.online_state == 0`.
  - `tepat satu device.offline untuk saudara`: satu event `device.offline` untuk `d_basi`.
  - `replay ditolak`: header identik dikirim dua kali: 200 lalu 401, `err` = (`signature_invalid`, `replay terdeteksi`).
  - Server Python di SQLite: replay meninggalkan transaksi terbuka sehingga request berikutnya 500 `database is locked`; karena itu server dihidupkan ulang setelah `replay ditolak`, dan dua pemeriksaan replay dijalankan paling akhir.
  - `replay bersamaan`: dua thread (barrier) mengirim header dan body identik: status terurut `[200, 401]`.

- [ ] **Step 2: Jalankan di Python, SQLite dan Postgres.** Expected: `Semua 31 pemeriksaan lolos.` Aturan Global Constraints berlaku bila ada yang gagal.
- [ ] **Step 3: Commit.** `git commit -m "test(kontrak): suite heartbeat HP dan HMAC perangkat"`.

### Task 4: Kerangka `web/`, `/healthz`, dan metode tak didukung

**Files:**
- Create: `web/package.json`, `web/tsconfig.json`, `web/next.config.ts`, `web/.gitignore` (`node_modules`, `.next`), `web/vitest.config.ts`
- Create: `web/lib/http.ts`, `web/lib/http.test.ts`
- Create: `web/app/healthz/route.ts`, `web/app/api/v2/[...path]/route.ts`, `web/app/v1/listener/[...path]/route.ts`

**Interfaces:**
- Produces di `web/lib/http.ts`:
  - `ALLOW = "GET, HEAD, POST, OPTIONS"`
  - `json(status: number, body: unknown, headers?: HeadersInit): Response` (Content-Type `application/json`)
  - `methodNotAllowed(): Response`: 405, header `Allow`, body `{"code":"method_not_allowed","message":"Metode HTTP tidak didukung; gunakan GET, HEAD, atau POST."}`
  - `options(): Response`: 204, header `Allow`, body kosong
  - `unsupported = { PUT, PATCH, DELETE, OPTIONS }`: objek handler siap di-spread ke `export` setiap route (`export const { PUT, PATCH, DELETE, OPTIONS } = unsupported`).
- Scripts `package.json`: `dev`, `build`, `start`, `test` (`vitest run`).

- [ ] **Step 1: Tulis tes unit yang gagal** `web/lib/http.test.ts`: `methodNotAllowed()` berstatus 405, `Allow` = `ALLOW`, body ter-parse `code === "method_not_allowed"`; `options()` berstatus 204 dengan body kosong.
- [ ] **Step 2: Jalankan, pastikan gagal.** Run: `npm --prefix web test`. Expected: modul tidak ditemukan.
- [ ] **Step 3: Implementasikan** `web/lib/http.ts`; `app/healthz/route.ts` (`GET` mengembalikan `json(200, {ok: true})`, `HEAD` diekspor sama dengan `GET`, plus `unsupported`); kedua route catch-all untuk sementara hanya mengekspor `unsupported` (tanpa `GET`/`POST`).
  - Dependensi: `next`, `react`, `react-dom`, `postgres`; dev: `typescript`, `@types/node`, `@types/react`, `vitest`. Tanpa ESLint, Tailwind, atau `create-next-app`.
  - Impor antarberkas memakai path relatif (tanpa alias `@/`), jadi Vitest tidak perlu konfigurasi alias.
  - Belum ada halaman, jadi belum ada `layout.tsx`; tambahkan layout minimal hanya bila `next build` memintanya.
  - Bila `server.js` standalone muncul di subfolder lain dari `.next/standalone/`, set `outputFileTracingRoot` ke folder `web`.
- [ ] **Step 4: Jalankan tes unit dan suite kontrak dasar terhadap Next.js.** Run: `npm --prefix web test`, lalu build dan suite dasar dengan `QT_SERVER_CMD` (lihat bagian Cara menjalankan). Expected: unit lolos; `Semua 13 pemeriksaan lolos.`
- [ ] **Step 5: Commit.** `git commit -m "feat(web): kerangka Next.js, healthz, dan 405 seragam"`.

### Task 5: Modul database

**Files:**
- Create: `web/lib/db.ts`, `web/lib/db.test.ts`

**Interfaces:**
- Produces:
  - `schemaName(env?: Record<string, string | undefined>): string`: membaca `DB_SCHEMA` (bawaan `"qris"`), melempar `Error("DB_SCHEMA tidak valid: ...")` sesuai aturan di Global Constraints.
  - `type Tx` (transaksi `postgres`).
  - `withDb<T>(fn: (tx: Tx) => Promise<T>): Promise<T>`: klien tunggal per proses dari `DATABASE_URL` (`prepare: false`, `max` dari `DB_POOL_MAX` bawaan 5, int8 di-parse ke `number`), membuka `sql.begin`, menjalankan `SET LOCAL search_path TO <schemaName()>` dulu, lalu `fn`.
  - `nowMs(): number` (`Date.now()`).
  - `closeDb(): Promise<void>`: menutup klien; dipakai `afterAll` di tes.

- [ ] **Step 1: Tulis tes yang gagal** `web/lib/db.test.ts`:

```ts
expect(schemaName({})).toBe("qris");
for (const bad of ["public", "pg_x", "information_schema", "Bad-Name", ""]) {
  expect(() => schemaName({ DB_SCHEMA: bad })).toThrow("DB_SCHEMA tidak valid");
}
it.skipIf(!process.env.TEST_DATABASE_URL)("bigint menjadi number", async () => {
  process.env.DATABASE_URL = process.env.TEST_DATABASE_URL; process.env.DB_SCHEMA = "test_vitest";
  const [r] = await withDb((tx) => tx`SELECT 1766102400999::bigint AS t, current_setting('search_path') AS sp`);
  expect(r.t).toBe(1766102400999);
  expect(r.sp).toBe("test_vitest");
});
```

  Catatan: string kosong harus ditolak, tidak jatuh ke bawaan; bawaan hanya bila `DB_SCHEMA` tidak ada.
- [ ] **Step 2: Jalankan, pastikan gagal.** Run: `npm --prefix web test`. Expected: modul tidak ditemukan.
- [ ] **Step 3: Implementasikan** `web/lib/db.ts`. `DB_SCHEMA` sudah tervalidasi, jadi `tx.unsafe` aman untuk `SET LOCAL`.
- [ ] **Step 4: Jalankan dengan dan tanpa `TEST_DATABASE_URL`.** Expected: semua lolos; tanpa env, tes bigint dilewati.
- [ ] **Step 5: Commit.** `git commit -m "feat(web): modul DB dengan search_path per transaksi"`.

### Task 6: Galat API dan autentikasi HMAC perangkat

**Files:**
- Create: `web/lib/errors.ts`, `web/lib/device-auth.ts`, `web/lib/device-auth.test.ts`

**Interfaces:**
- Consumes: `json` dari Task 4, `Tx` dari Task 5.
- Produces:
  - `class ApiError extends Error { status: number; code: string }`, konstruktor `(status, code, message?)`; `message` bawaan = `code` (sama dengan `server/security.py:18-20`).
  - `apiErrorResponse(e: unknown): Response`: `ApiError` jadi `json(status, {code, message})`; galat lain dicatat ke `console.error` lalu `json(500, {code: "internal", message: <pesan Python>})`. Salin pesan 500 dari `server/http_app.py:556-560`.
  - `expectedSignature(secret: Uint8Array, ts: string, method: string, path: string, body: string): string`
  - `type DeviceRow` (kolom tabel `devices`, `secret: Uint8Array`)
  - `authDevice(tx: Tx, headers: Headers, method: string, path: string, rawBody: string): Promise<DeviceRow>`: urutan cek dan galat sama dengan `server/security.py:131-166`: tak dikenal 401 `device_unknown`; dicabut 403 `device_revoked`; ts (setelah di-trim) tidak cocok `^[+-]?\d+(_\d+)*$` 401 `signature_invalid` (meniru `int()` Python; string kanonik tetap memakai ts apa adanya); `|now_s - ts| > 300` 401 `signature_invalid` pesan `timestamp di luar jendela 300 detik`; tanda tangan beda (pembanding waktu-konstan, panjang beda = beda) 401 `signature_invalid`; `INSERT INTO seen_signatures` melanggar kunci (kode `23505`) 401 `signature_invalid` pesan `replay terdeteksi`.

- [ ] **Step 1: Tulis tes yang gagal** `web/lib/device-auth.test.ts` dengan vektor dari Python (`secret` = 32 byte `k`):

```ts
const k = new TextEncoder().encode("k".repeat(32));
expect(expectedSignature(k, "1766102400", "POST", "/v1/listener/heartbeat", '{"a":1}'))
  .toBe("614f86ec3c9d55a3936b8960f39aa874a0926e0f4a983f44a07dcc3d29808235");
expect(expectedSignature(k, "1766102400", "POST", "/v1/listener/heartbeat", '{"t":"Gorengan Léon"}'))
  .toBe("f986c142567f3a16282dbb12b9d10710b6410709832885b943b0da1fb1b7dea5");
const e = new ApiError(401, "device_unknown");
expect([e.status, e.code, e.message]).toEqual([401, "device_unknown", "device_unknown"]);
```

- [ ] **Step 2: Jalankan, pastikan gagal.** Run: `npm --prefix web test`.
- [ ] **Step 3: Implementasikan** `errors.ts` dan `device-auth.ts` (`node:crypto` `createHmac`, `timingSafeEqual`).
- [ ] **Step 4: Jalankan, pastikan lolos.** Run: `npm --prefix web test`.
- [ ] **Step 5: Commit.** `git commit -m "feat(web): ApiError dan autentikasi HMAC perangkat"`.

### Task 7: Layanan perangkat dan pencatatan event

**Files:**
- Create: `web/lib/services/devices.ts`, `web/lib/services/events.ts`, `web/lib/services/time.test.ts`, `web/lib/services/time.ts`

**Interfaces:**
- Consumes: `Tx`, `nowMs` (Task 5).
- Produces:
  - `isoSeconds(ms: number | null): string | null`: `null` bila `ms` kosong atau 0; selain itu UTC `YYYY-MM-DDTHH:MM:SSZ` dengan detik dipotong (bukan dibulatkan).
  - `MERCHANT_PACKAGES: string[]`: salin persis dari `server/services.py:26-31`.
  - `DEVICE_ONLINE_WINDOW_S = 420`.
  - `merchantPackages(tx, merchantId): Promise<string[]>`, `merchantConfig(tx, merchantId): Promise<MerchantConfig>`: bentuk dan urutan field sama dengan `server/services.py:57-86`.
  - `refreshDeviceStates(tx, merchantId): Promise<void>`: sama dengan `server/services.py:233-248`.
  - `recordEvent(tx, merchantId, type, livemode: boolean, data: object, invoiceId?: string | null): Promise<string>`: sama dengan `server/services.py:576-620` (id `evt_` + 32 hex, amplop `{id, type, livemode, created_at, data}`, endpoint `events` berisi `*` atau daftar koma, cadangan `merchants.webhook_url`), tanpa notifikasi. Beri komentar `// shortcut: notifikasi belum dikirim; dipindah ke after() di fase 2`.

- [ ] **Step 1: Tulis tes yang gagal** `time.test.ts`: `isoSeconds(1766102400999) === "2025-12-19T00:00:00Z"`, `isoSeconds(0) === null`, `isoSeconds(null) === null`.
- [ ] **Step 2: Jalankan, pastikan gagal.**
- [ ] **Step 3: Implementasikan** keempat berkas. Logika DB tidak diuji unit di sini; pagarnya suite kontrak di Task 8.
- [ ] **Step 4: Jalankan, pastikan lolos.** Run: `npm --prefix web test`.
- [ ] **Step 5: Commit.** `git commit -m "feat(web): konfigurasi merchant, status HP, dan record_event"`.

### Task 8: Route heartbeat HP

**Files:**
- Modify: `web/app/v1/listener/[...path]/route.ts`

**Interfaces:**
- Consumes: `withDb`, `authDevice`, `apiErrorResponse`, `json`, `unsupported`, `merchantConfig`, `refreshDeviceStates`.
- Produces: `GET`, `HEAD`, dan `POST` yang memanggil satu dispatcher `handleListener(req: Request, method: "GET" | "POST"): Promise<Response>`; `HEAD` diperlakukan sebagai `GET` seperti `server/http_app.py:511`.

- [ ] **Step 1: Implementasikan dispatcher** sesuai urutan `server/http_app.py:757-783`: baca body mentah; `path = new URL(req.url).pathname`; empat `withDb` terpisah (titik commit seperti Python): (1) `authDevice`; (2) `UPDATE devices SET last_seen_at`; (3) `refreshDeviceStates` (SELECT diurut `id`); (4) cabang rute. Cabang rute: bila `path === "/v1/listener/heartbeat" && method === "POST"`: `UPDATE devices SET last_heartbeat = <body, 2000 karakter pertama>` dan `json(200, {config, sleeping: false})`; selain itu `ApiError(404, "not_found")`. Rute `pair`, `events`, `check`, dan `invoices` menyusul di fase 2. Galat dijawab `apiErrorResponse`.
- [ ] **Step 2: Jalankan suite kontrak listener terhadap Next.js.** Build ulang, lalu `QT_SERVER_CMD` seperti di bagian Cara menjalankan, dengan `python test_contract_listener.py`. Expected: `Semua 31 pemeriksaan lolos.`
- [ ] **Step 3: Jalankan ulang suite dasar terhadap Next.js.** Expected: `Semua 13 pemeriksaan lolos.`
- [ ] **Step 4: Commit.** `git commit -m "feat(web): heartbeat HP setara server Python"`.

### Task 9: Panduan menjalankan dan verifikasi akhir

**Files:**
- Create: `web/README.md`

- [ ] **Step 1: Tulis `web/README.md`**: tujuan folder (rujuk spec), cara `npm install`, `npm test`, `npm run build`, dan menjalankan suite kontrak terhadap Next.js (isi bagian Cara menjalankan di atas). Sebutkan bahwa skema dibuat `server/db.py`, bukan Next.js.
- [ ] **Step 2: Verifikasi penuh.** Semua harus lolos:
  - `npm --prefix web test` dengan `TEST_DATABASE_URL`
  - `python test_testdb_switch.py`
  - `test_contract_dasar.py` dan `test_contract_listener.py`, masing-masing di Python SQLite, Python Postgres, dan Next.js
  - `python test_e2e.py`, `python test_api_v2.py`, `python test_superior.py`, `python test_db_compat.py` (SQLite) tetap lolos
  - `test_parity.py`: hanya kegagalan lama `SDK Node bekerja` yang boleh muncul
- [ ] **Step 3: Cek tanda pisah panjang di baris tambahan.** Run: `git diff main -U0 | python -c "import sys; print(sum(l.startswith(b'+') and b'\xe2\x80\x94' in l for l in sys.stdin.buffer.read().splitlines()))"`. Expected: `0`.
- [ ] **Step 4: Commit.** `git commit -m "docs(web): cara menjalankan suite kontrak terhadap Next.js"`.
