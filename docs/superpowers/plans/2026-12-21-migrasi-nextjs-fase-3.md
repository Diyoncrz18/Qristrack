# Migrasi Next.js Fase 3: API Merchant v1 dan v2

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Semua endpoint `/api/v1/*` dan `/api/v2/*` (API key dan scope, idempotency, pembatas laju di Postgres, tagihan buat/daftar/detail/batal/simulasi, events long-poll `wait=30`, qris, devices, `openapi.json`) di Next.js menjawab persis seperti server Python, dibuktikan `server/test_api_v2.py` dan suite kontrak baru `server/test_contract_api.py` yang lolos di Python SQLite, Python Postgres, dan Next.js.

**Architecture:** Suite kontrak `test_contract_api.py` ditulis lebih dulu dengan server Python sebagai sumber kebenaran, datanya diisi langsung ke DB seperti `test_contract_bayar.py`. `test_api_v2.py` diubah agar tidak lagi menyiapkan data lewat dasbor (dasbor baru pindah di fase 5). Logika murni yang baru (base64 gaya Python, `json.dumps` untuk ETag, `parse_qs`, normalisasi IP) diuji dengan vektor dari Python. Pembatas laju pindah ke tabel Postgres `rate_hits` yang dibuat `server/db.py`. Handler v1 dan v2 memakai ulang layanan fase 2 (`invoiceJson`, `createInvoice`, `expireInvoices`, `recordEvent`, `refreshDeviceStates`).

**Tech Stack:** Next.js 16 (App Router, standalone), TypeScript, paket `postgres` 4.x, Vitest, Node 24; Python 3.12 untuk suite kontrak dan generator vektor.

**Spec:** `docs/superpowers/specs/2026-12-19-migrasi-nextjs-design.md` (baris fase 3, Keputusan 1, 2, 6, 7, 10). Rencana fase 2 (gaya, helper, keputusan yang tetap berlaku): `docs/superpowers/plans/2026-12-21-migrasi-nextjs-fase-2.md`.

## Global Constraints

- Kontrak HTTP identik dengan server Python: status, header yang dibaca klien (`Location`, `ETag`, `RateLimit-*`, `Retry-After`, `Idempotency-Replayed`, `X-Request-Id`), field JSON, kode galat. v1 menjawab galat `{"code","message"}`; v2 menjawab `application/problem+json`, kecuali galat sebelum routing (413/400 dari `readBody`, 500) yang tetap `{"code","message"}`. Byte JSON boleh beda; isi hasil parse harus sama.
- Server Python adalah sumber kebenaran. Bila pemeriksaan kontrak gagal di server Python, yang dibetulkan pemeriksaannya, bukan server Python.
- `server/` hanya boleh diubah di: `server/test_*.py`, `server/testdb.py`, tabel baru `rate_hits` di `SCHEMA` `server/db.py` dan `server/schema_pg.sql`. `scripts/run_suites.py` dan `scripts/test_run_suites.py` boleh diubah.
- Next.js tidak pernah menjalankan DDL.
- Setiap titik `c.commit()` di Python menjadi satu `withDb` terpisah, urutannya sama; satu-satunya pengecualian adalah pembuatan tagihan (Keputusan 4).
- Panjang dan potongan teks dihitung per code point (`cpLen`, `cpSlice`), bukan `s.length`.
- Teks dari Python disalin persis, termasuk tanda pisah pendek (U+2013) di `Bilangan bulat 1–1440.`.
- Port uji: 8788, 8789, 8790 (fase 1 dan 2), 8798 (`test_api_v2.py`), 8800 (`test_contract_api.py`, baru). Jangan pakai 8791 (produksi) atau 8795 (pratinjau).
- Jangan menyentuh `C:\MY FOLDER\QRIS-TRACKING\data`. `DATABASE_URL` dan `TEST_DATABASE_URL` tidak pernah dicetak atau di-commit.
- Semua teks (kode, komentar, dokumen, pesan commit) tanpa tanda pisah panjang (U+2014). Pesan commit tanpa baris atribusi atau Co-Authored-By.
- Kerjakan di cabang `migrasi/fase-3`, worktree `C:\MY FOLDER\QRIS-TRACKING\wt-nextjs-fase-3`. Push, PR, dan merge masing-masing hanya setelah pemilik setuju.

## Keputusan fase 3

1. **Gerbang `test_api_v2.py` tanpa dasbor.** Suite itu menyiapkan data lewat `/register`, form `/qris`, dan `/settings/api-keys`, yang baru pindah di fase 5. Persiapannya diganti isian DB langsung (`testdb.execute`) dan server dinyalakan lewat `testdb.launch` agar `QT_SERVER_CMD` berlaku. Pemeriksaan yang memang menguji dasbor dipindah: `key utama tidak tampil lagi di settings` dan `halaman docs` dihapus karena sudah ada di `test_e2e.py` (baris 132 dan 447); `DB: key utama ter-hash`, `DB: key tambahan ter-hash`, dan `rotasi ... tenggang 24 jam` pindah ke `test_superior.py` (gerbang fase 5). Pemeriksaan dalam-proses `_v2_rate_limit` diganti versi black-box. Kontrak rinci dijaga suite baru `test_contract_api.py`.
2. **Pembatas laju di tabel Postgres `rate_hits (key TEXT NOT NULL, hit_at BIGINT NOT NULL)`** dengan indeks `(key, hit_at)` dan RLS aktif, ditambahkan di `SCHEMA` `server/db.py` (SQLite, tidak dipakai Python) dan `server/schema_pg.sql` agar pemeriksaan kesamaan skema `test_db_compat.py` tetap berlaku (jumlah tabel ber-RLS 16 menjadi 17). Setiap hit satu transaksi sendiri (hit Python tercatat walau request lalu gagal). Jendela geser sama dengan Python: hit dihitung bila `hit_at > now - window`. Sapuan `DELETE ... WHERE hit_at <= now - 300000` paling sering sekali per 60 detik per instans, sama dengan `_sweep_rate_state`. Dua request yang persis bersamaan di batas kuota bisa sama-sama lolos (Python pun tanpa kunci); diterima. Tabel ini dipakai ulang di fase 5 untuk percobaan login, tautan bayar, dan pendaftaran.
3. **IP klien.** `X-Forwarded-For` hanya dipercaya bila `VERCEL=1` (Vercel menimpa header itu) atau `TRUST_PROXY=1`. Selain itu semua klien berbagi bucket `"unknown"`; inilah batas gagal pairing yang tidak bergantung IP yang dijanjikan fase 2, jadi tidak ada batas global terpisah. IP yang dipercaya dinormalkan seperti `str(ipaddress.ip_address(x))` Python 3.12. `server/testdb.py` mengisi `TRUST_PROXY=1` agar pemeriksaan per IP di suite bayar tetap berjalan di Next.js; Python mengabaikannya.
4. **Idempotency dalam satu transaksi.** Python menyerialkan request ber-`Idempotency-Key` dengan kunci proses. Di Next.js: satu `withDb` yang diawali `pg_advisory_xact_lock(hashtextextended('idem:' || merchant || ':' || key, 0))`, lalu cek `idempotency_keys`, buat tagihan, dan simpan respons. Agar tidak butuh koneksi kedua (16 request bersamaan dengan pool 5 akan buntu), `createInvoice` menerima `tx` dan menjalankan tiap percobaan kode unik dalam `tx.savepoint`: percobaan yang gagal `23505` dibatalkan beserta pembaruan round robin-nya, sama dengan `c.rollback()` Python. Hasil yang terlihat sama; bedanya hanya atomisitas (tagihan dan baris idempotency di-commit bersama). Jalur listener dan v1 ikut memakai bentuk baru ini.
5. **Long-poll.** Setiap putaran (tidur 1 detik, lalu ambil event) satu `withDb`, jadi koneksi tidak ditahan saat tidur. Batas 5 long-poll aktif per merchant tetap di memori (`Map`) per instans, dengan komentar `shortcut:`. Route v2 mengekspor `maxDuration = 60` karena `wait=30` menahan fungsi lebih dari 30 detik.
6. **`last_used_at` tanpa cache memori.** Ganti `_touch_cache` Python dengan `UPDATE ... WHERE id=$1 AND (kolom IS NULL OR kolom < now - 60000)` dalam `withDb` sendiri. Efeknya sama: paling sering sekali per menit per key.
7. **`/api/docs` dan `/static/swagger-*` pindah ke fase 5** bersama halaman lain dan berkas statis; `test_e2e.py` sudah memeriksanya.
8. **Perbedaan yang diterima** (dicatat dengan komentar `shortcut:` di kodenya): path persis `/api/v1/` dan `/api/v2/` tanpa segmen dijawab 404 bawaan Next.js; IPv6 berzona (`fe80::1%eth0`) menjadi `"unknown"`; header yang dikirim ganda digabung Node (`a, b`) sedangkan Python mengambil yang pertama; `instance` problem kehilangan `?` kosong di ujung path. Karakter NUL di teks tetap 500 di kedua server sampai PR Python temuan fase 2 dicerminkan sebelum fase 6.

## Review Focus

1. POS mengulang `POST /api/v2/invoices` ber-`Idempotency-Key` sama saat yang pertama masih jalan (16 bersamaan): semuanya 201, satu tagihan, pool tidak buntu (Task 7, `idempotensi bersamaan`).
2. Integrasi menelusuri halaman tagihan dengan kursor melewati dua tagihan ber-`created_at` sama: tidak ada yang hilang atau ganda (Task 8, `limit dan kursor`).
3. Long-poll `wait` menerima event yang muncul di tengah penantian dalam sekitar satu detik, tanpa menahan transaksi selama tidur (Task 9, `long-poll menerima event`, `long-poll tanpa transaksi menggantung`).
4. Kuota laju tetap berlaku antar-instans dan setelah restart karena tersimpan di Postgres (Task 2, suite bayar `pair: batas per IP 429` di Next.js; Task 6, `laju per key`).
5. Key yang dibatasi QRIS tidak pernah melihat tagihan atau event QRIS lain lewat daftar, detail, batal, maupun kursor events (Task 8, `daftar terbatas`, `detail tidak ditemukan`, `batal`; Task 9, `events terbatas`).

## Cara menjalankan suite (dipakai semua task)

Sama dengan fase 2, dari `server/`. `TEST_DATABASE_URL` menunjuk cluster uji lokal `.pgtest` (port 5433, trust auth, database `qris_test`) dan hanya diisi di sesi terminal. Bila cluster mati: `Start-Process "C:\Program Files\PostgreSQL\18\bin\pg_ctl.exe" -ArgumentList '-D','"C:\MY FOLDER\QRIS-TRACKING\.pgtest"','-o','"-p 5433"','start' -WorkingDirectory "C:\MY FOLDER\QRIS-TRACKING\.pgtest"`.

```powershell
python test_contract_api.py                                     # Python, SQLite
$env:TEST_DATABASE_URL = "<url cluster uji>"; python test_contract_api.py   # Python, Postgres
npm --prefix ..\web run build
$env:QT_SERVER_CMD = "node .next/standalone/server.js"; $env:QT_SERVER_CWD = "../web"; python test_contract_api.py   # Next.js
Remove-Item Env:QT_SERVER_CMD, Env:QT_SERVER_CWD, Env:TEST_DATABASE_URL
```

Lolos berarti baris terakhir `Semua N pemeriksaan lolos.` (`test_api_v2.py`: `Semua N pemeriksaan API v2 lolos.`). Tes unit web: `npm --prefix web run test:coverage` dengan `TEST_DATABASE_URL` dan `npm --prefix web run typecheck`.

---

### Task 1: Vektor Python dan helper murni baru

**Files:**
- Modify: `server/test_vektor_web.py`, `web/lib/vektor-python.json` (hasil generator), `web/lib/py.ts`, `web/lib/py.test.ts`, `web/lib/http.ts`, `web/lib/http.test.ts`
- Create: `web/lib/openapi.json` (hasil generator), `web/lib/client-ip.ts`, `web/lib/client-ip.test.ts`

**Interfaces:**
- Produces di `web/lib/py.ts`:
  - `pyStrip(s: string): string`: `str.strip()` Python (buang karakter `PY_SPACE` di kedua ujung).
  - `pyB64UrlDecode(s: string): Uint8Array | null`: sama dengan `base64.urlsafe_b64decode(s.encode())`; `null` bila Python melempar `binascii.Error`.
  - `pyB64UrlEncode(b: Uint8Array): string`: sama dengan `base64.urlsafe_b64encode(b).decode()` (dengan padding `=`).
  - `pyDumps(v: unknown, sortKeys = false): string`: sama dengan `json.dumps(v, sort_keys=sortKeys)` untuk `null`, boolean, bilangan bulat (`number` atau `bigint`), string, array, objek polos; nilai lain melempar.
- Produces di `web/lib/http.ts`: `qsFirst(url: URL, key: string): string | null`: nilai pertama yang tidak kosong untuk `key`, sama dengan `(parse_qs(query).get(key) or [None])[0]`.
- Produces di `web/lib/client-ip.ts`: `canonicalIp(s: string): string | null` (sama dengan `str(ipaddress.ip_address(s))`, `null` bila `ValueError`). `clientIp` menyusul di Task 2.
- Produces di `server/test_vektor_web.py`: bagian `b64`, `dumps`, `qs`, `ip`, dan berkas kedua `web/lib/openapi.json` (`json.dumps(openapi_spec.spec(), ensure_ascii=True, indent=1) + "\n"`) dengan pemeriksaan `openapi mutakhir`.

- [ ] **Step 1: Tambah bagian generator.**
  - `b64`: `{"s": s, "hex": base64.urlsafe_b64decode(s.encode()).hex() atau None bila binascii.Error}` untuk `""`, `"YQ=="`, `"YQ"`, `"YQ="`, `"YQ==="`, `"=YQ=="`, `"YWJj"`, `"YW Jj"`, `"YW!Jj"`, `"YQ==YWJj"`, `"Y"`, `"YWJjZA"`, `"YWJjZA="`, `"YWJjZA=="`, `"-_-_"`, `"+/+/"`, `"é"`, `"YR=="`, dan `base64.urlsafe_b64encode(b"1766102400000|inv_1").decode()`.
  - `dumps`: `{"json": t, "hasil": json.dumps(json.loads(t), sort_keys=True)}` untuk teks JSON `{"b": 1, "a": [true, null, -5]}`, `{"s": "\u00e9\ud83d\ude00\u0000\u007f\"\\/\b\f\n\r\t\u001f"}`, `{"x": "\ud800"}`, `{"z": {"y": 1, "x": {}}, "a": []}`, `"teks"`, `12345678901234567`.
  - `qs`: `{"q": q, "hasil": {k: v[0] for k, v in parse_qs(q).items()}}` untuk `"limit="`, `"limit=&limit=5"`, `"limit=+2+"`, `"a=%ZZ"`, `"a=%C3%28"`, `"a=1;b=2"`, `"a+b=c+d"`, `"types=a,b&types=c"`, `"x"`, `"=y"`, `"limit=%EF%BC%92"`.
  - `ip`: `{"s": s, "hasil": str(ipaddress.ip_address(s)) atau None}` untuk `"203.0.113.10"`, `"2001:DB8::1"`, `"2001:db8:0:0:0:0:0:1"`, `"2001:0db8:0000:0000:0001:0000:0000:0001"`, `"2001:db8::"`, `"::"`, `"::1"`, `"1.2.3.04"`, `"1.2.3"`, `"bukan-ip"`, `""`. Jangan masukkan alamat IPv4-mapped (keluaran `str` berubah di Python 3.13) atau alamat berzona (Keputusan 8).
  - `--tulis` juga menulis `web/lib/openapi.json`; tanpa argumen, bandingkan berkas itu dengan `openapi_spec.spec()`.
- [ ] **Step 2: Tulis vektor.** Run: `python test_vektor_web.py --tulis` lalu `python test_vektor_web.py`. Expected: `Semua 11 pemeriksaan lolos.`
- [ ] **Step 3: Tes yang gagal.** `py.test.ts`: tiap entri `b64` (`null` atau `Buffer.from(hasil, "hex")`), tiap `dumps` (`pyDumps(JSON.parse(json), true) === hasil`), `pyB64UrlEncode(new TextEncoder().encode("1766102400000|inv_1"))` sama dengan entri terakhir `b64`, `pyStrip("\x85\xa0 a b\u3000") === "a b"`, `pyDumps(1.5)` dan `pyDumps(undefined)` melempar. `http.test.ts`: untuk tiap entri `qs`, `qsFirst(new URL("http://x/?" + q), k)` sama dengan `hasil[k]` untuk tiap kunci, dan `qsFirst(..., "tidakada") === null`. `client-ip.test.ts`: tiap entri `ip`, plus `canonicalIp("fe80::1%eth0") === null`.
- [ ] **Step 4: Jalankan, pastikan gagal.** Run: `npm --prefix web test`.
- [ ] **Step 5: Implementasikan.** `pyB64UrlDecode`: ganti `-`/`_` menjadi `+`/`/`, lalu ikuti `a2b_base64` mode tidak ketat CPython 3.12: karakter di luar alfabet dilewati; `=` saat posisi kuartet `>= 2` menambah hitungan pad, dan bila posisi + pad `>= 4` penguraian berhenti dengan sukses; karakter data mengatur ulang hitungan pad; di akhir tanpa berhenti, posisi kuartet `1` atau `2`/`3` berarti galat (`null`). `pyDumps`: pemisah `, ` dan `: `, karakter di luar `0x20..0x7e` di-escape per unit UTF-16 sebagai `\uXXXX` heksa kecil kecuali `\b \f \n \r \t`, plus `\"` dan `\\`. `qsFirst`: `url.searchParams.getAll(key).find((v) => v !== "") ?? null`. `canonicalIp`: `isIP` 4 dikembalikan apa adanya, 6 lewat `new URL("http://[" + s + "]").hostname` tanpa kurung siku, galat `URL` menjadi `null`.
- [ ] **Step 6: Jalankan, pastikan lolos.** Run: `npm --prefix web test` dan `npm --prefix web run typecheck`.
- [ ] **Step 7: Commit.** `git commit -m "feat(web): base64, json.dumps, parse_qs, dan IP gaya Python dengan vektor"`.

### Task 2: Pembatas laju di Postgres dan IP klien tepercaya

**Files:**
- Modify: `server/db.py` (`SCHEMA`), `server/schema_pg.sql`, `server/test_db_compat.py` (16 menjadi 17), `server/testdb.py` (`TRUST_PROXY`), `web/lib/rate-limit.ts`, `web/lib/rate-limit.test.ts`, `web/lib/client-ip.ts`, `web/lib/client-ip.test.ts`, `web/lib/listener.ts`, `web/vitest.config.ts`

**Interfaces:**
- Consumes: `canonicalIp` (Task 1), `withDb`, `nowMs`.
- Produces:
  - `hitRate(key: string, windowS: number, now?: number): Promise<{ count: number; oldest: number }>` di `rate-limit.ts`: satu `withDb` yang (bila `sweepDue(now)`) menyapu baris lama, `INSERT` hit, lalu `count` dan `min(hit_at)` hit dalam jendela, termasuk hit ini.
  - `sweepDue(now: number): boolean`: `true` paling sering sekali per 60 detik per instans.
  - `clientIp(headers: Headers, env?: Record<string, string | undefined>): string` di `client-ip.ts` (bawaan `process.env`): Keputusan 3.
  - `rateHits` dan `hitRateLimit` dihapus.

- [ ] **Step 1: DDL.** `SCHEMA` `server/db.py`: `CREATE TABLE IF NOT EXISTS rate_hits (key TEXT NOT NULL, hit_at INTEGER NOT NULL); CREATE INDEX IF NOT EXISTS idx_rate_hits ON rate_hits (key, hit_at);`. `schema_pg.sql`: sama dengan `BIGINT` dan `{schema}.`, plus `ALTER TABLE {schema}.rate_hits ENABLE ROW LEVEL SECURITY;`. `test_db_compat.py`: angka tabel ber-RLS 17.
- [ ] **Step 2: Jalankan Python.** Run: `python test_unit_db.py`, `python test_contract_bayar.py` (SQLite), lalu `python scripts/run_suites.py --mode postgres --only test_contract_bayar.py`. Expected: lolos. `test_db_compat.py` memakai port 8795 dan hanya dijalankan CI.
- [ ] **Step 3: Tes yang gagal.** `client-ip.test.ts`: tanpa `TRUST_PROXY`/`VERCEL`, `clientIp` dengan XFF `203.0.113.10` adalah `"unknown"`; dengan `{TRUST_PROXY: "1"}`: `"203.0.113.10, 10.0.0.1"` menjadi `"203.0.113.10"`, `" 2001:DB8::1 "` menjadi `"2001:db8::1"`, `"bukan-ip"` dan tanpa header menjadi `"unknown"`; `{VERCEL: "1"}` berlaku sama dengan `TRUST_PROXY`. `rate-limit.test.ts`: `sweepDue(T)` `true`, `sweepDue(T + 59_999)` `false`, `sweepDue(T + 60_000)` `true`.
- [ ] **Step 4: Jalankan, pastikan gagal.**
- [ ] **Step 5: Implementasikan** `hitRate`, `sweepDue`, `clientIp`. `pair` di `listener.ts` memakai `(await hitRate("pair:" + clientIp(req.headers), 300)).count > 20`; pesan galat tetap. `testdb.server_env` menambah `TRUST_PROXY="1"`. `vitest.config.ts`: `lib/rate-limit.ts` dikecualikan dari cakupan (dijaga suite kontrak), `lib/client-ip.ts` ambang `penuh`.
- [ ] **Step 6: Jalankan** `test:coverage`, typecheck, build, lalu `test_contract_bayar.py` dan `test_contract_listener.py` terhadap Next.js. Expected: semua lolos (bayar 92, listener 31).
- [ ] **Step 7: Commit.** `git commit -m "feat: pembatas laju di tabel rate_hits dan IP klien tepercaya"`.

### Task 3: Suite kontrak API merchant (kebenaran dari Python)

**Files:**
- Create: `server/test_contract_api.py`
- Modify: `scripts/run_suites.py` (`_API`, mode `nextjs`, `TEST_PORTS` tambah 8800), `scripts/test_run_suites.py`

**Interfaces:**
- Consumes: `testdb.cleanup/launch/wait_ready/execute/query/BACKEND` (port 8800, suite `contract_api`, berkas `test_contract_api.db`), `qris.make_dynamic`, `qris.build_static_sample`, `openapi_spec.spec`.
- Produces: suite yang dijalankan ulang di Task 5 sampai 9. Helper: `call(method, path, body=None, key=MAIN, headers=None, raw=None, bearer=False)` berbasis `http.client` yang mengembalikan `(status, headers, body_bytes)` (header tak peka huruf besar; `key=None` tanpa header kunci; `bearer=True` memakai `Authorization: Bearer`; `raw` dikirim apa adanya; `headers` boleh berisi `Host`), `prob(b)` (dict problem), `err(b) -> (code, message)`, `raw_413(path)`, `iso(ms)` (sama dengan `services._iso`), `sha(k)` (SHA-256 heksa), `b64(s)` (`urlsafe_b64encode` teks).

- [ ] **Step 1: Tulis data awal** lewat `testdb.execute` setelah server siap (`now` ms, `HOUR = 3_600_000`, `T = now - HOUR`, key plaintext berupa konstanta di suite):
  - `merchants` (`api_key='hashed:<id>'`, `api_key_hash=sha(key)`, `api_key_prefix='qris_'`, `api_key_last4`, `password_hash='x'`, email unik): `m_api` (`MAIN`, `api_key_prev_hash=sha(PREV)`, `api_key_prev_expires=now+HOUR`), `m_lain` (`LAIN`, prev `PREV_LEWAT` kedaluwarsa `now-1`), `m_buat` (`BUAT`), `m_daftar` (`DAFTAR`), `m_ev` (`EV`).
  - `api_keys` (`key='hashed:<id>'`, `key_hash`, `scopes`, `mode`, `qris_ids`, `expires_at`, `revoked`): milik `m_api`: `k_baca` (`invoices:read`), `k_tulis` (`invoices:write`), `k_detail` (tiga scope), `k_uji` (tiga scope, `mode='test'`), `k_batas` (tiga scope, `qris_ids='qr_1'`), `k_mati` (`revoked=1`), `k_lewat` (`expires_at=now-1`), `k_tenggang` (`expires_at=now+HOUR`), `k_laju` (tiga scope), `k_spasi` (`scopes=' events:read ,, invoices:read '`); `k_buat2` (`m_buat`); `k_uji_daftar` (test) dan `k_batas_daftar` (`qris_ids='qd_1,qd_x'`) milik `m_daftar`; `k_uji_ev` (test) dan `k_batas_ev` (`qris_ids='qe_1'`) milik `m_ev`.
  - `qris_accounts` `m_api`: `qr_1` `'Kasir 1'` `dana` `build_static_sample("TOKO SATU")` `nmid='ID111'` `now`; `qr_2` `'Kasir 2'` `gopay` `build_static_sample("TOKO DUA")` `nmid=NULL` `now+1`; `qr_mati` `usable=0` `now+2`.
  - `devices` `m_api` (`secret=b"k"*32`): `d_on` (`'HP Aktif'`, `'0.3.0'`, `last_seen_at=now`, `online_state=1`, `paired_at=now-2*HOUR`), `d_off` (`'HP Lama'`, `'0.2.0'`, `last_seen_at=now-HOUR`, `online_state=1`, `paired_at=now-HOUR`), `d_cabut` (`revoked=1`).
  - `invoices` `m_api` (live, `pending`, `expires_at=now+HOUR` kecuali disebut lain): `ap_kedaluwarsa` (`expires_at=now-1000`), `ap_detail` (`qr_1`), `ap_tanpa_qris` (`qris_id=NULL`), `ap_batal`, `ap_batal_luar` (`qr_2`), `ap_batal_dalam` (`qr_1`), `ap_live_sim`, `ap_uji` dan `ap_uji_batal` (`livemode=0`, `qris_id=NULL`); `al_1` milik `m_lain`. Nominal berbeda-beda.
  - `qris_accounts` usable: `qd_1`, `qd_2` milik `m_daftar`; `qe_1`, `qe_2` milik `m_ev`.
  - `invoices` `m_daftar` (`pending` ber-`expires_at=now+HOUR` kecuali disebut lain): `da_exp` (`qd_2`, `pending`, `created_at=T`, `expires_at=now-1000`), `da_1` (`qd_1`, `paid`, `reference_id='R-1'`, `T+1`), `da_2` (`qd_2`, `cancelled`, `'R-1'`, `T+2`), `da_3a` dan `da_3b` (`qd_2`, `expired`, keduanya `T+3`), `da_4` (`qd_1`, `pending`, `T+4`), `da_uji` (`livemode=0`, `pending`, `T+5`).
  - `invoices` `m_ev`: `inv_e1` (`qe_1`, `paid`), `inv_e2` (`qe_2`, `paid`), `inv_e3` (`qe_1`, `pending`, `expires_at=now+HOUR`). `api_events` `m_ev` (`data` = `json.dumps` amplop `{id, type, livemode, created_at, data}`, dengan `data = {"invoice": {"id": <tagihan>}}` bila tagihan disebut, selain itu `{}`): `evt_e1` `payment.paid` (`inv_e1`, `T+1`), `evt_e2a` `device.online` (tanpa invoice, `T+2`), `evt_e2b` `payment.paid` (`inv_e2`, `T+2`), `evt_e3` `payment.paid` (`inv_e2`, `T+3`), `evt_e4` `payment.paid` (`inv_e1`, `T+4`), `evt_e5` `payment.unmatched` (`T+5`), `evt_e6` `payment.expired` (`inv_e1`, `T+7`), `evt_uji` `payment.paid` `livemode=0` (`T+6`).
- [ ] **Step 2: Tulis pemeriksaan, berurutan per bagian.** Satu `check` per pemeriksaan. Problem dibandingkan per field; `title`/`detail` yang tidak disebut tidak diperiksa. Key bawaan `MAIN` kecuali disebut lain.

  **A. API v1** (`/api/v1`):
  - `v1 tanpa key`, `v1 Bearer tidak dibaca` (hanya `Authorization: Bearer MAIN`): 401 `err == ("api_key_missing", "api_key_missing")`; `v1 key salah` dan `v1 key tambahan ditolak` (`BACA`): `api_key_invalid`; `v1 key lama dalam tenggang` (`PREV`): `GET /api/v1/invoices` 200.
  - `v1 buat 201`: `{"amount": "5000", "description": "Kopi", "qrisId": "qr_2"}`: 201; kunci `payment` tepat 13 kunci `invoice_json`; `amount 5000`, `qrisLabel "Kasir 2"`, `qrString == make_dynamic(build_static_sample("TOKO DUA"), payable)`, `referenceId ""`, `livemode True`.
  - `v1 amount tidak sah`: `True`, `1.5`, `[1]`, `{}`, `"abc"`, `0`, tanpa `amount`: semua 400 `amount_invalid`.
  - `v1 keterangan`: `None` 201 `description ""`; `["x"]` dan `"a\ud800"` 400 `description_invalid`. `v1 qrisId tidak sah` (`"qr_mati"`): 400 `qris_not_found`. `v1 JSON rusak` (`"{"`): 400 `invalid_json`, `Content-Type` `application/json`.
  - `v1 kedaluwarsa otomatis`: setelah `GET /api/v1/invoices`, `ap_kedaluwarsa` berstatus `expired` dan tepat satu `api_events` `payment.expired` untuknya.
  - `v1 daftar`: `payments` paling banyak 50, `createdAt` tidak naik, memuat `ap_uji` dengan `livemode False` (v1 tidak menyaring mode).
  - `v1 detail`: `GET /api/v1/invoices/ap_detail` dan `/api/v1/invoices/ap_detail/lain` 200 `payment.id == "ap_detail"`; `al_1` 404 `invoice_not_found`; `POST /api/v1/invoices/ap_detail` dan `GET /api/v1/lain` 404 `not_found`; `PUT /api/v1/invoices` 405 `method_not_allowed`.
  - `v1 laju 429`: 130 `GET /api/v1/invoices` dengan `LAIN`: 120 pertama 200, ke-121 429 `err == ("rate_limited", "Terlalu banyak request. Batas 120 request/menit.")`.

  **B. v2 umum, laju, qris, perangkat**:
  - `openapi sama dengan Python`: `GET /api/v2/openapi.json` tanpa key: 200, `Content-Type` `application/json`, `json.loads(b) == openapi_spec.spec()`. `openapi HEAD`: 200, body kosong. `openapi POST butuh key`: 401 `unauthorized`.
  - `tanpa key 401`: `GET /api/v2/invoices?limit=5` tanpa key: `Content-Type` `application/problem+json`, `X-Request-Id` cocok `[0-9a-f]{32}`, body tepat `{"type": "https://qrislistener.local/problems/unauthorized", "title": "Tidak terautentikasi", "status": 401, "detail": "Sertakan header X-API-Key atau Authorization: Bearer.", "instance": "/api/v2/invoices?limit=5", "code": "unauthorized"}`.
  - `Origin ditolak lebih dulu`: `Origin: https://contoh.id` tanpa key dan dengan `MAIN`: 403 `browser_not_allowed`, title `Permintaan browser tidak diizinkan`, detail `API key hanya untuk server-ke-server.`.
  - `Bearer`: `"Bearer   " + MAIN + "  "` 200; `"bearer " + MAIN` 401; `X-API-Key: salah` plus Bearer `MAIN` 401; `X-API-Key` kosong plus Bearer `MAIN` 200.
  - `key tambahan`: `MATI` dan `LEWAT` 401, `TENGGANG` 200. `key utama lama`: `PREV` 200, `PREV_LEWAT` 401.
  - `last_used_at terisi`: setelah request `BACA`, `api_keys.last_used_at` dan `merchants.api_key_last_used_at` (`m_api`) terisi dalam 60 detik terakhir.
  - `judul Inggris`: tanpa key dengan `Accept-Language` `en-US,en;q=0.9` dan `EN`: title `Unauthorized`; `id-ID`: `Tidak terautentikasi`.
  - `scope kurang`: `BACA` `POST /api/v2/invoices` `{"amount": 1000}`: 403 `forbidden_scope`, title `Scope tidak cukup`, detail `Endpoint ini memerlukan scope invoices:write.`; `TULIS` pada `GET /api/v2/invoices`, `GET /api/v2/qris`, `GET /api/v2/events`: detail menyebut `invoices:read`, `invoices:read`, `events:read`; `SPASI` `GET /api/v2/events` 200.
  - `kedaluwarsa sebelum routing`: `DAFTAR` `GET /api/v2/tidakada?a=1`: 404 `not_found`, title `Endpoint tidak ditemukan`, `instance "/api/v2/tidakada?a=1"`; `da_exp` kini `expired` dan ada `payment.expired` untuknya.
  - `endpoint tak dikenal`: `POST /api/v2/qris` dan `GET /api/v2/invoices/ap_detail/cancel`: 404 `not_found`. `413 v2`: `raw_413("/api/v2/invoices")`: 413, `Content-Type` `application/json`, `err == ("body_too_large", "body_too_large")`. `DELETE /api/v2/invoices`: 405.
  - `header laju`: request pertama `LAJU`: `RateLimit-Limit "120"`, `RateLimit-Remaining "119"`, `RateLimit-Reset "60"`, `X-Request-Id` 32 heksa.
  - `laju per key`: 120 request `LAJU` berikutnya: 119 pertama 200, terakhir 429 `rate_limited`, title `Terlalu banyak request`, detail `Batas 120 request/menit per API key.`, `RateLimit-Remaining "0"`, `Retry-After` sama dengan `RateLimit-Reset`, `1 <= int(Reset) <= 60`. `key lain tidak terblokir`: `BACA` 200. `v1 tidak menghabiskan v2`: `LAIN` `GET /api/v2/invoices` 200.
  - `qris live`: `data == [{"id": "qr_1", "label": "Kasir 1", "provider": "dana", "nmid": "ID111", "usable": True}, {"id": "qr_2", "label": "Kasir 2", "provider": "gopay", "nmid": "", "usable": True}]`. `qris mode uji` (`UJI`): tiga entri, terakhir `usable False`. `qris terbatas` (`BATAS`): hanya `qr_1`.
  - `perangkat`: `GET /api/v2/devices`: `data == [{"id": "d_on", "name": "HP Aktif", "app_version": "0.3.0", "online": True, "last_seen_at": iso(now)}, {"id": "d_off", "name": "HP Lama", "app_version": "0.2.0", "online": False, "last_seen_at": iso(now - HOUR)}]`. `device.offline tercatat`: satu `api_events` `device.offline` dengan `data.device == {"id": "d_off", "name": "HP Lama", "online": False}`; `online_state` `d_off` 0.

  **C. v2 buat tagihan** (`POST /api/v2/invoices`):
  - `batas buat per akun`: 120 POST body mentah `"{"` dengan `BUAT`: semua 400 `invalid_json` (title `Body bukan JSON valid`); lalu satu dengan `BUAT2`: 429 `rate_limited`, detail `Batas 120 pembuatan invoice/menit per akun.`, `Retry-After "60"`, `RateLimit-Limit "120"`.
  - `201 dan Location`: `{"amount": 50000, "description": "Topup", "reference_id": "ORD-1"}`: 201; `Location == "/api/v2/invoices/" + id`; kunci tepat `id amount unique_code payable fee currency description reference_id livemode status qr_string qris_label created_at expires_at paid_at pay_url`; `fee 0`, `currency "IDR"`, `qris_label "Kasir 1"`, `qr_string == make_dynamic(build_static_sample("TOKO SATU"), payable)`, `expires_at - created_at` 900 detik, `paid_at None`, `pay_url == "http://127.0.0.1:8800/pay/" + id`, `RateLimit-Limit "120"`.
  - `pay_url`: `X-Forwarded-Proto: https` memberi `https://127.0.0.1:8800/pay/`; `X-Forwarded-Proto: HTTPS` memberi `http://127.0.0.1:8800/pay/`; `Host: toko.contoh` memberi `https://toko.contoh/pay/`.
  - `masa berlaku`: `expires_in_minutes` 1 dan 1440: selisih 60 dan 86400 detik.
  - `validasi berurutan`: `{"amount": 1.5, "description": 5, "reference_id": None, "expires_in_minutes": 0, "qris_id": 1, "expected_nmid": 2, "require_detection": "ya"}`: 422 `validation_failed`, title `Validasi gagal`, `detail ""`, `errors ==` tujuh `{field, message}` berurutan: `amount` `Wajib bilangan bulat positif (rupiah), maksimal 999999999999999.`; `description` dan `reference_id` `Maksimal 255 karakter.`; `expires_in_minutes` `Bilangan bulat 1–1440.`; `qris_id` dan `expected_nmid` `Harus berupa string.`; `require_detection` `Harus boolean (true/false).`.
  - `amount tidak sah`: `True`, `1.0`, `"5"`, `0`, `-1`, `10**15`, `None`, tanpa `amount`: 422, satu-satunya error `amount`. `expires_in_minutes tidak sah`: `True`, `1441`, `1.0`: error `expires_in_minutes`.
  - `keterangan 255 emoji`: `"😀"*255` 201 dan sama persis; `"😀"*256` 422 `description`.
  - `teks surrogate`: `description` `"a\ud800"` 422 `description_invalid` title `Invoice tidak bisa dibuat` tanpa kunci `errors`; `reference_id` surrogate `reference_invalid`; `qris_id` `"x\ud800"` `qris_not_found`.
  - `JSON bukan objek`: `"[1]"`: 400 `invalid_json`.
  - `qris_id`: `"qr_2"` `qris_label "Kasir 2"`; `"qr_mati"` dan `"qr_x"` 422 `qris_not_found`.
  - `round robin`: `UPDATE merchants SET qris_strategy='round_robin', last_qris_id=NULL WHERE id='m_api'`; tiga kali buat: label `["Kasir 1", "Kasir 2", "Kasir 1"]`; kembalikan `'first'`.
  - `expected_nmid`: `"ID111"` 201; `"ID999"` 409 `nmid_mismatch` title `Invoice tidak bisa dibuat`, dengan `Accept-Language: en` title `NMID mismatch`; `qris_id "qr_2"` dengan `expected_nmid ""` 201.
  - `require_detection`: `MAIN` `True` 201; `LAIN` `True` 409 `detection_offline`; `LAIN` `False` 201 dengan `qr_string ""` dan `qris_label ""`.
  - `key terbatas QRIS`: `BATAS` `qris_id "qr_2"` 422 `qris_not_found`; tanpa `qris_id` `qris_label "Kasir 1"`.
  - `mode uji`: `UJI` `{"amount": 7000, "qris_id": "qr_x", "expected_nmid": "zzz", "require_detection": True}`: 201, `livemode False`, `qris_label "QRIS TEST"`, `qr_string == make_dynamic(build_static_sample("QRIS TEST"), payable)`.
  - `idempotensi`: kunci `order-1`: 201 dengan `Location`; ulang body sama: 201, body hasil parse sama, `Idempotency-Replayed "true"`, tanpa `Location`, ada `RateLimit-Limit`; body beda: 422 `idempotency_key_reused`, title `Idempotency-Key dipakai ulang`, detail `Kunci yang sama dipakai dengan body berbeda.`; JSON sama dengan spasi berbeda (raw): 422 `idempotency_key_reused`; `LAIN` dengan kunci dan body sama: 201 dengan id lain.
  - `idempotensi gagal tidak disimpan`: kunci `order-mati` dengan `qris_id "qr_mati"`: 422; `UPDATE qris_accounts SET usable=1 WHERE id='qr_mati'`; ulang: 201; kembalikan `usable=0`; baris `idempotency_keys` `order-mati` `response_status == 201`.
  - `idempotensi dipotong 255`: kunci `"k"*300`: 201; baris DB berkunci `"k"*255`.
  - `idempotensi bersamaan`: 16 thread (`threading.Barrier(16)`) dengan kunci `order-race` dan `{"amount": 77000, "description": "balapan"}`: semua 201, satu id, tepat satu tagihan `m_api` berketerangan `balapan`.

  **D. v2 daftar, detail, batal, simulasi**:
  - `daftar urut` (`DAFTAR`): id `[da_4, da_3b, da_3a, da_2, da_1, da_exp]`, `pagination == {"next_cursor": None, "has_more": False}`.
  - `limit dan kursor`: `limit=2`: `[da_4, da_3b]`, `has_more True`, `next_cursor == b64(f"{T+3}|da_3b")`; halaman 2 `[da_3a, da_2]`; halaman 3 `[da_1, da_exp]`, `next_cursor None`.
  - `limit dijepit`: `limit=0` 1 entri; `limit=1000`, `limit=` 6 entri; `limit=%202%20` dan `limit=%EF%BC%92` 2 entri; `limit=abc` 422 `errors == [{"field": "limit", "message": "Harus bilangan bulat."}]`.
  - `filter status`: `status=expired` `[da_3b, da_3a, da_exp]`; `status=` 6 entri; `status=bogus` 422 field `status` `Status tidak dikenal.`. `filter reference_id`: `reference_id=R-1` `[da_2, da_1]`.
  - `kursor tidak sah`: `!!!`, `b64("tanpa-pemisah")`, `b64(f"{10**30}|x")`, `b64("-5|x")`, `b64("abc|x")`, dan kursor halaman 2 tanpa `=`: semua 422 field `cursor` `Kursor tidak valid.`. `kursor dengan sisipan`: kursor halaman 2 dengan `%21` disisipkan setelah karakter keempat: sama dengan halaman 2.
  - `daftar mode uji` (`UJI_DAFTAR`): `[da_uji]`. `daftar terbatas` (`BATAS_DAFTAR`): `[da_4, da_1]`.
  - `detail` (`DETAIL`, `ap_detail`): 200, 16 kunci, `ETag == '"' + sha256(json.dumps(json.loads(body), sort_keys=True).encode()).hexdigest()[:32] + '"'`, ada `RateLimit-Limit`. `304`: `If-None-Match` ETag itu: 304, body kosong, `ETag` sama; `If-None-Match: "lain"`: 200.
  - `detail tidak ditemukan`: `tidakada`, `al_1`, `ap_uji` (key live), `ap_detail` dengan `UJI`, `ap_batal_luar` dengan `BATAS`: 404 `invoice_not_found`, title `Invoice tidak ditemukan`. `detail tanpa QRIS untuk key terbatas`: `BATAS` `ap_tanpa_qris` 200.
  - `batal`: `DETAIL` `POST /api/v2/invoices/ap_batal/cancel`: 200 `status "cancelled"`; satu `payment.cancelled` untuk `ap_batal` dengan `livemode` 1; ulang: 409 `invoice_not_pending`, title `Invoice tidak bisa dibatalkan`, detail `Hanya invoice pending yang bisa dibatalkan.`; `BACA`: 403 `forbidden_scope`; `al_1`: 404; `BATAS` `ap_batal_luar` 404, `ap_batal_dalam` 200. `batal mode uji`: `UJI` `ap_uji_batal` 200, `payment.cancelled` dengan `livemode` 0.
  - `simulasi`: `DETAIL` `ap_uji`: 403 `test_mode_only`, title `Khusus mode uji`, detail `Simulasi hanya untuk API key mode uji.`; `UJI` `ap_live_sim`: 403 `test_mode_only` `detail ""`; `UJI` `ap_uji`: 200 `status "paid"`, `paid_at` terisi, DB `paid_event_id == "simulation"`, satu `payment.paid` `livemode` 0 dengan `data.paid_via == "simulation"`; ulang: 409 `invoice_not_pending`, title `Invoice tidak bisa disimulasikan`, detail `Hanya invoice pending yang bisa disimulasikan.`; `tidakada` dan `al_1`: 404; `BACA`: 403 `forbidden_scope`.

  **E. v2 events** (`EV` kecuali disebut lain; `evs(b)` = daftar id event):
  - `events urut`: `GET /api/v2/events`: `events` sama dengan `json.loads(data)` baris `evt_e1, evt_e2a, evt_e2b, evt_e3, evt_e4, evt_e5, evt_e6` berurutan, `next "evt_e6"`. `events kosong` (`BUAT`): `{"events": [], "next": None}`.
  - `after dan limit`: `limit=2` `[evt_e1, evt_e2a]` `next "evt_e2a"`; `after=evt_e2a&limit=2` `[evt_e2b, evt_e3]`; `limit=0` satu event; `after=evt_tidakada` dan `after` = id event milik `m_api` (`testdb.query` satu id `api_events` `m_api`): 422 field `after` `Kursor event tidak dikenal.`; `limit=x` dan `wait=x`: 422 field `wait/limit` `Harus bilangan bulat.`.
  - `types`: `payment.paid,device.online,payment.paid` `[evt_e1, evt_e2a, evt_e2b, evt_e3, evt_e4]`; `%20payment.unmatched%20,%20` `[evt_e5]`; 20 tipe berbeda 200; 21 tipe 422 field `types` `Maksimal 20 tipe event.`.
  - `events mode uji` (`UJI_EV`): `[evt_uji]`.
  - `events terbatas` (`BATAS_EV`): tanpa filter `[evt_e1, evt_e4, evt_e6]`; `types=payment.paid&limit=1` `[evt_e1]` `next "evt_e1"`; lanjut `after=evt_e1` `[evt_e4]`; `after=evt_e6` `{"events": [], "next": "evt_e6"}`.
  - `long-poll habis waktu`: `types=payment.refunded&wait=2`: 200 `{"events": [], "next": None}`, lama `>= 1.9` detik. `wait negatif`: `wait=-5`: lama `< 1.5` detik.
  - `long-poll menerima event`: thread `GET /api/v2/events?types=payment.cancelled&wait=10`; 1,5 detik kemudian `POST /api/v2/invoices/inv_e3/cancel`; thread selesai: 200, satu event `payment.cancelled` dengan `data.invoice.id == "inv_e3"`, lama antara 1,5 dan 8 detik. `long-poll tanpa transaksi menggantung`: bila `testdb.BACKEND == "postgres"`, satu detik setelah thread mulai, `SELECT count(*) FROM pg_stat_activity WHERE state = 'idle in transaction' AND pid <> pg_backend_pid()` bernilai 0.

- [ ] **Step 3: Jalankan di Python SQLite dan Postgres.** Expected keduanya `Semua N pemeriksaan lolos.` dengan N sama. Aturan Global Constraints berlaku bila ada yang gagal; catat perubahan pemeriksaan di pesan commit.
- [ ] **Step 4: Daftarkan suite**: `server/test_contract_api.py` setelah `test_contract_bayar.py` di `_API` dan mode `nextjs`; `TEST_PORTS` tambah 8800; pemeriksaan `mode nextjs hanya kontrak` di `scripts/test_run_suites.py` disesuaikan. Run: `python scripts/test_run_suites.py`.
- [ ] **Step 5: Commit.** `git commit -m "test(kontrak): suite API merchant v1 dan v2 dari server Python"`.

### Task 4: `test_api_v2.py` tanpa dasbor

**Files:**
- Modify: `server/test_api_v2.py`, `server/test_superior.py`

**Interfaces:**
- Consumes: `testdb.launch/wait_ready/execute/query`.

- [ ] **Step 1: Ubah persiapan `test_api_v2.py`.** Server lewat `testdb.launch(8798, "api_v2", DB_FILE)` dan `testdb.wait_ready`. Setelah siap: `api_key = "qris_" + secrets.token_urlsafe(32)`; isi merchant `m_v2` (email `v2@test.id`, `api_key='hashed:m_v2'`, hash, prefix, last4) dan QRIS `q1` (`build_static_sample()`). Hapus `form`, cookie jar, dan pembacaan CSRF.
- [ ] **Step 2: Pindahkan dan ganti pemeriksaan.**
  - Hapus `key utama tidak tampil lagi di settings`, `halaman docs`, `DB: key utama ter-hash, plaintext hilang`, `DB: key tambahan ter-hash, plaintext hilang` (Keputusan 1).
  - Key `k1`, `k2`, `rk`, dan QRIS `q2` diisi lewat `testdb.execute`: `k1` dengan `expires_at = now + 24 jam` (keadaan sesudah rotasi), `k2` baru, `rk` dengan `qris_ids = q1`, `q2` dengan `created_at` setelah `q1`. Pemeriksaan rotasi menjadi `key lama dalam tenggang dan key baru jalan` (`s1 == 200 and s2 == 200`); pemeriksaan kedaluwarsa dan sisanya tetap.
  - `(h)` menjadi black-box: key `uji-a` dan `uji-b` (tiga scope) diisi lewat DB; 121 `GET /api/v2/invoices` dengan `uji-a`: ke-120 200 dan ke-121 429; `uji-b` 200. Nama pemeriksaan tetap.
- [ ] **Step 3: Tambah di `test_superior.py`** setelah `refresh tidak menggandakan key`, memakai key `prg-test` dari banner respons POST-nya (regex `_banner` `test_api_v2.py`, ditangkap sebelum `h` ditimpa) dan key utama hasil register: `DB: key utama ter-hash, plaintext hilang`, `DB: key tambahan ter-hash, plaintext hilang`, dan `rotasi: key lama + baru jalan, tenggang 24 jam` (`POST /settings/api-keys/<id>/rotate` dengan csrf), isi pemeriksaannya sama dengan versi lama di `test_api_v2.py`.
- [ ] **Step 4: Jalankan** `test_api_v2.py` dan `test_superior.py` di Python SQLite dan Postgres. Expected: keduanya lolos.
- [ ] **Step 5: Commit.** `git commit -m "test: test_api_v2 tanpa dasbor, pemeriksaan dasbor pindah ke test_superior"`.

### Task 5: Autentikasi API key dan API v1

**Files:**
- Create: `web/lib/api-keys.ts`, `web/lib/merchant-api.ts`, `web/app/api/v1/[...path]/route.ts`
- Modify: `web/lib/body.ts` (`amountArg` dipindah dari `listener.ts`), `web/lib/listener.ts`, `web/vitest.config.ts`

**Interfaces:**
- Consumes: `hitRate` (Task 2), `pyStrip` (Task 1), `readBody`, `jsonBody`, `withDb`, `createInvoice`, `invoiceJson`, `expireInvoices`.
- Produces:
  - Di `api-keys.ts`: `type MerchantRow = { id: string } & Record<string, unknown>`; `type KeyInfo = { scopes: Set<string>; mode: string; qrisIds: string[] | null; rateId: string; keyId: string | null }`; `authV1(headers: Headers): Promise<MerchantRow>` (port `server/security.py:169-186`, galat `ApiError(401, ...)`); `authV2(headers: Headers): Promise<{ merchant: MerchantRow; key: KeyInfo } | null>` (port `server/http_app.py:979-1028`). Hash = SHA-256 heksa atas UTF-8 nilai header. Pencatatan `last_used_at` menurut Keputusan 6.
  - Di `body.ts`: `amountArg(v: PyJson | undefined): bigint` (kode apa adanya dari `listener.ts`).
  - `handleV1(req: Request, method: "GET" | "POST"): Promise<Response>` di `merchant-api.ts`; route mengekspor `GET`, `HEAD = GET`, `POST`, `unsupported`, `dynamic = "force-dynamic"`.

- [ ] **Step 1: Jalankan suite kontrak terhadap Next.js, pastikan gagal** di `v1 tanpa key` (route belum ada).
- [ ] **Step 2: Implementasikan `api-keys.ts`.** `authV2`: key dari `X-API-Key`, bila kosong dari `Authorization` yang diawali tepat `Bearer ` lalu `pyStrip`; satu `withDb` untuk baris `api_keys` (`key_hash`, `revoked=0`; `expires_at` lewat menjadi `null`) dan merchant-nya, atau merchant lewat `api_key_hash` / `api_key_prev_hash` dengan `api_key_prev_expires > now`; scope = potongan `,` yang di-`pyStrip` dan tidak kosong; `qris_ids` kosong menjadi `null`; `rateId` `key:<id>` atau `main:<merchant>`; key utama memperoleh tiga scope, mode `live`.
- [ ] **Step 3: Implementasikan `handleV1`** sesuai `server/http_app.py:891-935`: `readBody`, `authV1`, `hitRate("v1:" + id, 60)` dengan batas 120 dan pesan `Terlalu banyak request. Batas 120 request/menit.`, lalu cabang `POST /api/v1/invoices` (`amountArg`, `description` tidak ada menjadi `""`, `qrisId`, 201 `{payment}`), `GET /api/v1/invoices` (`expireInvoices`, 50 terbaru, `{payments}`), `GET` path berawalan `/api/v1/invoices/` (id `path.split("/")[4]`, `expireInvoices`, 404 `invoice_not_found`, `{payment}`), selain itu 404 `not_found`. Semua galat lewat `apiErrorResponse`.
- [ ] **Step 4: `vitest.config.ts`**: `lib/api-keys.ts` dan `lib/merchant-api.ts` dikecualikan dari cakupan (dijaga suite kontrak).
- [ ] **Step 5: Jalankan** typecheck, `test:coverage`, build, lalu `test_contract_api.py` dan `test_contract_bayar.py` terhadap Next.js. Expected: api lolos bagian A, gagal pertama di bagian B; bayar 92.
- [ ] **Step 6: Commit.** `git commit -m "feat(web): autentikasi API key dan API merchant v1"`.

### Task 6: Kerangka API v2, qris, dan perangkat

**Files:**
- Create: `web/lib/merchant-api-v2.ts`, `web/lib/openapi.json` (sudah dari Task 1)
- Modify: `web/app/api/v2/[...path]/route.ts`, `web/vitest.config.ts`

**Interfaces:**
- Consumes: `authV2`, `KeyInfo`, `MerchantRow` (Task 5), `hitRate` (Task 2), `refreshDeviceStates`, `DEVICE_ONLINE_WINDOW_S`, `isoSeconds`, `expireInvoices`.
- Produces di `merchant-api-v2.ts`:
  - `RATE_LIMIT = 120`; `EN_TITLES: Record<string, string>` (salinan persis `_PROBLEM_TITLES_EN`, 13 entri).
  - `problem(req: Request, status: number, code: string, title: string, detail?: string, errors?: { field: string; message: string }[], extra?: Record<string, string>): Response`: port `server/http_app.py:938-951`. `instance` = `pathname + search` dari `req.url`; title Inggris bila `Accept-Language` (huruf kecil) diawali `en` dan kode ada di `EN_TITLES`; `X-Request-Id` = `randomUUID()` tanpa `-`, ditimpa `extra`.
  - `type Ctx = { req: Request; url: URL; method: "GET" | "POST"; raw: Uint8Array; merchant: MerchantRow; key: KeyInfo; livemode: boolean; rl: Record<string, string> }`: konteks yang dipakai cabang rute Task 7 sampai 9.
  - `handleV2(req: Request, method: "GET" | "POST"): Promise<Response>`.
- Route: `GET`, `HEAD = GET`, `POST`, `unsupported`, `dynamic = "force-dynamic"`, `maxDuration = 60`.

- [ ] **Step 1: Implementasikan `handleV2`** dengan urutan `server/http_app.py:543-575` dan `1055-1080`: `readBody` (galat `{"code","message"}`); `GET /api/v2/openapi.json` menjawab isi `openapi.json` sebelum pemeriksaan lain; `Origin` tidak kosong 403; `authV2` null 401; `hitRate(rateId, 60)`: `rl` = `RateLimit-Limit "120"`, `RateLimit-Remaining` `max(0, 120 - count)`, `RateLimit-Reset` `Math.trunc((oldest + 60000 - now) / 1000)`, `X-Request-Id`; `count > 120` 429 dengan `extra = {...rl, "Retry-After": rl["RateLimit-Reset"]}`; `expireInvoices(merchant.id)`; tabel rute; sisa 404 `not_found` tanpa `rl`. Helper scope `need(scope)` mengembalikan problem 403 atau `null`. Teks title dan detail disalin dari `http_app.py`.
- [ ] **Step 2: Cabang `GET /api/v2/qris` dan `GET /api/v2/devices`** sesuai `server/http_app.py:1364-1391` (scope `invoices:read`; QRIS `usable` saja di mode live; saring `qrisIds`; `nmid` NULL menjadi `""`; perangkat setelah `refreshDeviceStates`, `revoked=0`, `ORDER BY paired_at`, `online` dari jendela 420 detik, `last_seen_at` lewat `isoSeconds`). Respons sukses `json(200, obj, rl)`.
- [ ] **Step 3: `vitest.config.ts`**: `lib/merchant-api-v2.ts` dikecualikan dari cakupan.
- [ ] **Step 4: Jalankan** typecheck, `test:coverage`, build, lalu `test_contract_api.py` terhadap Next.js. Expected: lolos bagian A dan B, gagal pertama di bagian C.
- [ ] **Step 5: Commit.** `git commit -m "feat(web): kerangka API v2, laju per key, qris, dan perangkat"`.

### Task 7: v2 buat tagihan dan idempotency

**Files:**
- Modify: `web/lib/services/invoices.ts`, `web/lib/services/devices.ts`, `web/lib/merchant-api-v2.ts`, `web/lib/listener.ts`, `web/lib/merchant-api.ts`

**Interfaces:**
- Consumes: `Ctx`, `problem` (Task 6); `invoiceJson`, `INVOICE_TTL_S`, `PAID_LATE_GRACE_S`.
- Produces:
  - Di `invoices.ts`: `type CreateOpts = { referenceId?: PyJson; expiresMinutes?: number | null; livemode?: boolean; requireDetection?: boolean; expectedNmid?: string | null; allowedQrisIds?: string[] | null }`; `createInvoice(tx: Tx, merchantId: string, amount: bigint, description: PyJson | undefined, qrisId: PyJson | undefined, opts?: CreateOpts): Promise<InvoiceRow>` (menggantikan versi fase 2; mengembalikan baris yang dibaca ulang dalam `tx`); `type InvoiceResource`; `invoiceResource(tx: Tx, row: InvoiceRow, baseUrl: string): Promise<InvoiceResource>` (port `services.invoice_resource` ditambah `pay_url`, urutan kunci sama dengan Python).
  - Di `devices.ts`: `anyDeviceOnline(tx: Tx, merchantId: string): Promise<boolean>`.
  - Di `merchant-api-v2.ts`: `baseUrl(headers: Headers): string` (port `_base_url`, `X-Forwarded-Proto` dibandingkan persis).

- [ ] **Step 1: Ubah `createInvoice`** sesuai `server/services.py:298-409` dan Keputusan 4: validasi `amount`, `description`, `reference_id` (`reference_invalid`), `qris_id`, `expected_nmid` berurutan seperti Python; mode live memilih QRIS (dengan `allowedQrisIds`), round robin, cek `expectedNmid` (truthy, `nmid` NULL menjadi `""`), `requireDetection` lewat `anyDeviceOnline`; mode uji `qris_id = NULL`; TTL `max(60, min(86400, menit * 60))` detik; tiap percobaan kode unik (maksimal 100) dalam `tx.savepoint`, `23505` lanjut ke percobaan berikut, pemilihan QRIS hanya di percobaan pertama.
- [ ] **Step 2: Sesuaikan pemanggil fase 2.** Listener dan v1: `withDb(async (tx) => invoiceJson(tx, await createInvoice(tx, ...)))`.
- [ ] **Step 3: Jalankan** build lalu `test_contract_bayar.py` dan `test_contract_api.py` terhadap Next.js. Expected: bayar 92 (termasuk `tagihan bersamaan` dan `round robin bergantian`); api masih gagal pertama di bagian C.
- [ ] **Step 4: Cabang `POST /api/v2/invoices`** sesuai `server/http_app.py:1082-1185`: `need("invoices:write")`; `hitRate(merchant + ":create", 60)` di atas 120 menjadi 429 dengan `Retry-After "60"`; parse body seperti `jsonBody` tetapi galat menjadi problem 400 `invalid_json` `Body bukan JSON valid`; daftar `errors` tujuh field berurutan (bilangan bulat = `bigint` di `PyJson`; `description` dan `reference_id` tidak ada menjadi `""`, ada tapi `null` gagal; panjang lewat `cpLen`); lalu satu `withDb` idempotency (Keputusan 4) dengan kunci `cpSlice(header Idempotency-Key, 255)` dan `request_hash` SHA-256 heksa atas body mentah: replay menjawab `response_status`, `response_body` apa adanya, `{...rl, "Idempotency-Replayed": "true"}`; sukses 201 `{...rl, Location}` dan baris `idempotency_keys` (`ON CONFLICT DO NOTHING`) bila ada kunci. `ApiError` dari `createInvoice` menjadi problem 409 untuk `detection_offline` dan `nmid_mismatch`, selain itu 422, title `Invoice tidak bisa dibuat`.
- [ ] **Step 5: Jalankan** typecheck, `test:coverage`, build, lalu ketiga suite kontrak terhadap Next.js. Expected: dasar 13, listener 31, bayar 92; api lolos bagian A sampai C, gagal pertama di bagian D.
- [ ] **Step 6: Commit.** `git commit -m "feat(web): buat tagihan API v2 dengan idempotency berkunci advisory"`.

### Task 8: v2 daftar, detail, batal, dan simulasi

**Files:**
- Modify: `web/lib/services/invoices.ts`, `web/lib/merchant-api-v2.ts`

**Interfaces:**
- Consumes: `qsFirst`, `pyInt`, `pyB64UrlDecode`, `pyB64UrlEncode`, `pyDumps` (Task 1), `invoiceResource`, `baseUrl` (Task 7), `recordEvent`.
- Produces di `invoices.ts`:
  - `cancelInvoice(merchantId: string, invoiceId: string): Promise<boolean>`: port `server/services.py:169-179` (UPDATE dalam satu `withDb`, `payment.cancelled` dalam `withDb` berikutnya).
  - `simulateInvoice(merchantId: string, invoiceId: string): Promise<"ok" | "not_found" | "not_test" | "not_pending">`: port `server/services.py:203-224`; data event `{invoice, paid_via: "simulation"}`, `livemode` false.

- [ ] **Step 1: Cabang `GET /api/v2/invoices`** sesuai `server/http_app.py:1187-1248`: `limit` dari `qsFirst` (tidak ada menjadi `"20"`), `pyInt` null menjadi 422, dijepit 1..100; `status`; `reference_id` (truthy); `qrisIds` (`qris_id = ANY(...)`); kursor: `pyB64UrlDecode`, dekode UTF-8 fatal (BOM dipertahankan), pisah pada `|` pertama (harus dua bagian), `pyInt` bagian pertama, rentang `0..now + 7 hari`, semua kegagalan 422 `cursor`; `ORDER BY created_at DESC, id DESC LIMIT limit + 1`; `next_cursor = pyB64UrlEncode(utf8(created_at + "|" + id))`.
- [ ] **Step 2: Cabang detail** (`parts.length === 5`, `parts[3] === "invoices"`, GET): pencarian dengan `livemode`; key terbatas menolak tagihan ber-`qris_id` di luar daftar (tagihan tanpa `qris_id` tetap terlihat); `ETag = '"' + sha256(pyDumps(resource, true)).slice(0, 32) + '"'`; `If-None-Match` sama persis menjadi `new Response(null, { status: 304, headers: {...rl, ETag, "Content-Type": "application/json"} })`.
- [ ] **Step 3: Cabang `cancel` dan `simulate`** (`parts.length === 6`, POST) sesuai `server/http_app.py:1410-1446`; teks problem disalin persis.
- [ ] **Step 4: Jalankan** typecheck, `test:coverage`, build, lalu `test_contract_api.py` terhadap Next.js. Expected: lolos bagian A sampai D, gagal pertama di bagian E.
- [ ] **Step 5: Commit.** `git commit -m "feat(web): daftar, detail ETag, batal, dan simulasi tagihan API v2"`.

### Task 9: v2 events dan long-poll

**Files:**
- Modify: `web/lib/services/events.ts`, `web/lib/merchant-api-v2.ts`

**Interfaces:**
- Consumes: `qsFirst`, `pyInt`, `pyStrip` (Task 1), `Ctx`.
- Produces:
  - Di `events.ts`: `type ApiEventRow = { id: string; created_at: number; data: string }`; `fetchApiEvents(merchantId: string, livemode: boolean, types: string[], after: ApiEventRow | null, afterId: string | null, limit: number, qrisIds: string[] | null): Promise<{ rows: ApiEventRow[]; next: string | null }>`: port `fetch_events` (`server/http_app.py:1284-1336`) dalam satu `withDb`; untuk key terbatas, id tagihan dibaca aman dari `data.data.invoice.id` (bukan objek atau bukan string menjadi tanpa tagihan) dan `next` adalah baris terakhir yang diperiksa.
  - `pollCounts: Map<string, number>` di `merchant-api-v2.ts` dengan komentar `shortcut: hitungan long-poll aktif per instans, bukan global; pindah ke Postgres bila biaya fungsi jadi masalah`.

- [ ] **Step 1: Cabang `GET /api/v2/events`** sesuai `server/http_app.py:1250-1362`: scope `events:read`; `limit` (bawaan 100, dijepit 1..100) dan `wait` (bawaan 0, dijepit 0..30) lewat `pyInt`, salah satu gagal 422 field `wait/limit`; `types` dari `qsFirst` dipisah `,`, `pyStrip`, buang kosong, unik dengan urutan pertama, lebih dari 20 menjadi 422; `after` truthy dicari di `api_events` milik merchant (tanpa saring mode), tidak ada 422; ambil sekali; bila kosong dan `wait > 0` dan `pollCounts` merchant `< 5`: naikkan hitungan, ulangi tidur 1 detik lalu ambil sampai ada baris atau tenggat `wait` detik, turunkan hitungan di `finally`. Respons `{events: rows.map((r) => JSON.parse(r.data)), next}` dengan `rl`.
- [ ] **Step 2: Jalankan** typecheck, `test:coverage`, build, lalu `test_contract_api.py` terhadap Next.js. Expected: `Semua N pemeriksaan lolos.` dengan N sama dengan Task 3.
- [ ] **Step 3: Jalankan `test_api_v2.py` terhadap Next.js.** Expected: `Semua N pemeriksaan API v2 lolos.` dengan N sama dengan Task 4.
- [ ] **Step 4: Commit.** `git commit -m "feat(web): events API v2 dengan long-poll per putaran transaksi"`.

### Task 10: Dokumen dan verifikasi akhir

**Files:**
- Modify: `scripts/run_suites.py` (mode `nextjs` tambah `test_api_v2.py`), `scripts/test_run_suites.py`, `web/README.md`, `docs/superpowers/specs/2026-12-19-migrasi-nextjs-design.md` (tabel fase)

- [ ] **Step 1: Daftarkan `test_api_v2.py` di mode `nextjs`** setelah `test_contract_api.py`; perbarui pemeriksaan `mode nextjs hanya kontrak` (namanya menjadi `mode nextjs: kontrak dan API v2`). Run: `python scripts/test_run_suites.py`.
- [ ] **Step 2: `web/README.md`**: isi fase 3 (endpoint v1 dan v2 yang pindah, Keputusan 2 sampai 5 singkat, env `TRUST_PROXY`, tabel `rate_hits` dibuat `db.init()` server Python dan harus ada sebelum Next.js melayani), suite `test_contract_api.py` di port 8800, total pemeriksaan terbaru; ganti kalimat fase 2 yang menjanjikan aturan proxy dan batas gagal pairing dengan rujukan ke Keputusan 3.
- [ ] **Step 3: Spec**: baris fase 3 tabel menjadi "API merchant v1 dan v2: API key dan scope, idempotency, pembatas laju di tabel Postgres `rate_hits`, IP klien tepercaya, tagihan (buat, daftar, detail, batal, simulasi), events long-poll `wait=30`, qris, devices, `openapi.json`" dengan pagar "`test_contract_api.py` dan `test_api_v2.py` lolos di Python SQLite, Python Postgres, dan Next.js"; baris fase 5 menambah `/api/docs` dan berkas `/static/`, dengan satu kalimat alasan (halaman dan aset statis).
- [ ] **Step 4: Verifikasi penuh.** Semua harus lolos:
  - `npm --prefix web run typecheck`, `npm --prefix web run test:coverage` dengan `TEST_DATABASE_URL`, `npm --prefix web run build`
  - `python scripts/run_suites.py --mode sqlite`
  - `python scripts/run_suites.py --mode postgres --only test_contract_dasar.py --only test_contract_listener.py --only test_contract_bayar.py --only test_contract_api.py --only test_e2e.py --only test_api_v2.py --only test_superior.py` (`test_db_compat.py` dilewati di lokal karena memakai port 8795)
  - `python scripts/run_suites.py --mode nextjs`
  - `test_parity.py`: hanya kegagalan lama `SDK Node bekerja` yang boleh muncul
- [ ] **Step 5: Cek tanda pisah panjang.** Run: `python scripts/check_em_dash.py main`. Expected: lolos.
- [ ] **Step 6: Commit.** `git commit -m "docs(web): fase 3 API merchant dan pagar kontraknya"`.
