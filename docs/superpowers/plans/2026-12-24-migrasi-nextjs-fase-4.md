# Migrasi Next.js Fase 4: Webhook, Notifikasi, dan Tugas Terjadwal

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Next.js mengirim webhook dan notifikasi (Telegram, Discord, Slack) sendiri, mencoba ulang yang gagal, mencatat HP offline, dan membuang data lama, dengan perilaku yang sama seperti pekerja Python dan tanpa kiriman dobel atau hilang, juga saat server Python dan Next.js memakai database yang sama.

**Architecture:** `recordEvent` menjadwalkan percobaan pertama lewat `after()`. Route `GET /api/internal/cron` (dipanggil tiap menit, dijaga `CRON_SECRET`) mengerjakan sisanya: coba ulang, sapuan HP offline, retensi. Setiap pengirim, termasuk pekerja Python, wajib mengklaim baris `webhook_deliveries` lebih dulu dengan memajukan `next_retry_at` (sewa 120 detik) dalam transaksi pendek, lalu mengirim di luar transaksi. Suite kontrak baru ditulis dari perilaku Python sebelum kode Next.js ada.

**Tech Stack:** Next.js 16 (`after` dari `next/server`, standalone), TypeScript, `postgres` 4.x, `node:https` dan `node:net` bawaan, Vitest, Node 24; Python 3.12 untuk suite kontrak dan vektor. Tanpa dependensi baru.

**Spec:** `docs/superpowers/specs/2026-12-19-migrasi-nextjs-design.md` (baris fase 4, Keputusan 1, 2, 3, 9, 11, dan bagian Risiko utama). Gaya dan helper yang tetap berlaku: `docs/superpowers/plans/2026-12-21-migrasi-nextjs-fase-3.md`.

## Global Constraints

- Yang terlihat penerima webhook identik dengan Python: metode, header, tanda tangan, isi JSON, jadwal ulang `60, 300, 1800, 7200, 18000, 36000, 86400, 172800` detik (9 percobaan), dan arti kolom `status`, `status_code`, `attempts`, `error`, `delivered_at`.
- Server Python adalah sumber kebenaran. Bila pemeriksaan kontrak gagal di Python, yang dibetulkan pemeriksaannya.
- `server/` hanya boleh diubah di: `server/webhooks.py` (`_tick` dan satu helper klaim), `server/services.py` (`refresh_device_states`), `server/test_*.py`, `server/testdb.py`. `scripts/run_suites.py` dan `scripts/test_run_suites.py` boleh diubah.
- Tanpa perubahan skema. Next.js tidak pernah menjalankan DDL.
- Tidak ada HTTP keluar di dalam `withDb`: transaksi harus sudah selesai sebelum mengirim.
- URL webhook, URL notifikasi, dan token Telegram tidak pernah dicetak ke log. Pesan galat disamarkan seperti `_log_error` Python (`\w+://\S+` menjadi `<url>`).
- Port uji: 8788, 8789, 8790, 8798, 8800, dan 8801 (`test_contract_webhook.py`, baru). Jangan pakai 8791 (produksi) atau 8795 (pratinjau).
- Jangan menyentuh `C:\MY FOLDER\QRIS-TRACKING\data`. `DATABASE_URL` dan `TEST_DATABASE_URL` tidak pernah dicetak atau di-commit.
- Semua teks tanpa tanda pisah panjang (U+2014). Teks notifikasi lunas Python memang memuat karakter itu; di kode baru ditulis sebagai escape `\u2014`. Pesan commit tanpa baris atribusi atau Co-Authored-By.
- Kerjakan di cabang `migrasi/fase-4`, worktree `C:\MY FOLDER\QRIS-TRACKING\wt-nextjs-fase-4`. Push, PR, dan merge masing-masing hanya setelah pemilik setuju.

## Keputusan fase 4 (bisa diveto pemilik)

1. **Klaim berupa sewa di `next_retry_at`, bukan kunci yang ditahan.** Kiriman bisa 15 detik; menahan `FOR UPDATE` selama itu mengunci satu koneksi pooler per kiriman. Jadi `FOR UPDATE SKIP LOCKED` hanya dipakai saat memilih baris, lalu `next_retry_at` dimajukan 120 detik dan di-commit. Hasil kiriman hanya dicatat bila `next_retry_at` masih bernilai sewa milik pengirim itu. Tidak perlu kolom baru, dan pekerja Python lama pun melewati baris yang disewa karena belum jatuh tempo.
2. **Pekerja Python ikut mengklaim.** Sekarang `_tick` mengambil 20 baris lalu mengirim satu per satu tanpa menandai apa pun, jadi berbagi database dengan Next.js pasti bisa dobel. Klaimnya satu `UPDATE` bersyarat sebelum tiap kiriman. Perubahan ini baru melindungi produksi setelah server live dijalankan ulang dengan kode baru; sebelum itu Next.js tidak boleh diarahkan ke skema `qris`.
3. **Jaminannya "minimal sekali", dobel hanya bila proses mati.** Bila proses mati tepat setelah penerima menjawab 200 tetapi sebelum hasilnya dicatat, baris dikirim ulang setelah sewa habis. Ini tidak bisa dihindari pengirim webhook mana pun; `webhook-id` sama sehingga penerima bisa mengabaikannya, seperti yang sudah tertulis di `docs-site/webhook.html`.
4. **Status tagihan dan antrean webhook di-commit bersama (hanya Next.js).** Python meng-commit "lunas" dulu, lalu mencatat event di transaksi kedua. Bila langkah kedua gagal, HP mengirim ulang, server menjawab hasil tersimpan, dan webhook `payment.paid` tidak pernah ada. Di serverless, fungsi lebih mudah terputus di tengah. Next.js menggabungkan keduanya (Task 7). Kontrak HTTP tidak berubah. Task 7 bisa dicoret tanpa mengganggu task lain.
5. **SSRF: setara Python, ditambah alamat yang dikunci.** Aturan dan teks alasannya sama dengan `_url_blocked`. Python memeriksa DNS lalu `urllib` mencari DNS lagi, jadi domain yang berganti alamat di antaranya bisa lolos. Next.js memeriksa di dalam `lookup` koneksi, sehingga alamat yang diperiksa adalah alamat yang dihubungi. `node:https` tidak mengikuti redirect. `fetch` tidak dipakai karena tidak menyediakan `lookup` tanpa dependensi baru.
6. **Suite baru `test_contract_webhook.py` menjadi gerbang fase 4.** Bagian webhook `test_e2e.py` dan `test_superior.py` menyiapkan data lewat dasbor, yang baru pindah di fase 5. Suite baru mengisi DB langsung, seperti keputusan 1 fase 3. Kedua suite lama tetap wajib lolos di Python, dan menjadi gerbang Next.js di fase 5.
7. **Tombol dasbor ikut fase 5.** Tes notifikasi, tes webhook, dan "Kirim ulang" adalah form dasbor. Fase 4 menyediakan `postOut` dan `deliverDue(ids)` yang akan mereka pakai.
8. **Retensi berjalan pada menit 0 tiap jam** dari cron yang sama, atau saat dipanggil dengan `?retensi=1`. Backup lokal tidak dipindah (Keputusan 11 spec).
9. **Jadwal cron Vercel dipasang di fase 6.** Diubah pemilik pada 2026-12-24. Semula `web/vercel.json` dibuat di Task 6, karena dikira tidak berpengaruh sampai proyek Vercel ada. Ternyata proyek itu sudah aktif dan men-deploy `main` otomatis, sedangkan paket Hobby hanya mengizinkan cron sekali sehari: jadwal tiap menit membuat deploy gagal. Berkasnya dihapus; isinya ada di `web/README.md`.
10. **Perbedaan yang diterima** (dicatat di `web/README.md`):
    - Percobaan ulang pertama datang 60 sampai 120 detik setelah gagal (cron per menit), bukan 60 sampai 62 detik.
    - Batas 15 detik dihitung total, termasuk DNS dan TLS; Python menghitungnya per operasi soket.
    - Event yang tercatat saat `GET /api/v2/events?wait=30` baru dikirim setelah respons selesai, atau oleh cron.
    - Kiriman dalam satu kelompok (paling banyak 20) berjalan bersamaan, jadi urutan tiba tidak dijamin.
    - Teks `error` untuk kegagalan jaringan memakai pesan Node. Kata kunci yang dibaca `webhook_diagnosis` (`timed out`, `certificate`, `ssl`) tetap ada.
    - URL dinormalkan WHATWG: `https://127.1/` ditolak sebagai loopback, sedangkan Python menolaknya dengan alasan lain. URL yang tidak terbaca ditolak dengan `URL tidak valid`; Python memakai `skema tidak didukung` atau melempar galat.

## Bagaimana dobel dan hilang dicegah

| Kejadian | Yang terjadi |
|---|---|
| `after()` dan cron berebut baris yang sama | Klaim `SKIP LOCKED`: satu menang, yang lain melewati |
| Dua cron tumpang tindih | Sama |
| Pekerja Python memegang daftar 20 baris, Next.js mengklaim salah satunya | `UPDATE` bersyarat Python mengenai 0 baris, jadi dilewati |
| `after()` tidak pernah jalan | Baris tetap `pending` dan jatuh tempo; cron berikutnya mengirim |
| Proses mati saat mengirim | Sewa habis setelah 120 detik; cron mengirim ulang (Keputusan 3) |
| "Kirim ulang" ditekan saat kiriman berjalan | `next_retry_at` berubah, hasil kiriman lama tidak menimpa, kiriman ulang tetap terjadi |
| Transaksi event batal setelah `after()` dijadwalkan | `dispatchEvent` memeriksa event di DB dulu; tidak ada, tidak mengirim |
| Dua server menyapu HP offline bersamaan | `UPDATE devices` bersyarat; hanya yang mengubah baris yang mencatat event |
| Notifikasi | Hanya dikirim oleh server yang mencatat event-nya; tanpa coba ulang, sama dengan Python |

Mekanisme klaim campuran sudah dicoba di Postgres 18 lokal: 2.000 baris diperebutkan 4 pekerja gaya Next.js (1.732 baris) dan 4 gaya Python (268 baris), tanpa dobel. `after()` yang dipanggil dari dalam `withDb` juga terbukti jalan di build standalone Next.js 16.5.3, termasuk saat respons berupa galat.

## Review Focus

1. Penerima membuka koneksi lalu diam, menutup tanpa menjawab, atau menjawab `101`: kiriman selesai sebagai gagal dalam 15 detik, tidak menggantung (Task 3).
2. HP kembali online dan mengirim 50 event sekaligus: 50 webhook terkirim masing-masing sekali, pool 5 koneksi tidak buntu (Task 2, `batch 50`).
3. Pemilik menekan "Kirim ulang" saat kiriman pertama masih berjalan: kiriman ulang tidak tertimpa (Task 1 dan Task 2, `kirim ulang di tengah kiriman`).
4. `CRON_SECRET` lupa diisi: route tertutup untuk semua orang, termasuk `Bearer undefined` (Task 6).
5. URL memakai nama yang punya alamat publik sekaligus privat: ditolak, bukan mencoba alamat publiknya (Task 3).

## Cara menjalankan suite (dipakai semua task)

Sama dengan fase 3, dari `server/`. Cluster uji adalah `C:\MY FOLDER\QRIS-TRACKING\.pgtest` (trust auth, database `qris_test`), biasanya di port 5433.

**Periksa dulu cluster mana yang menjawab.** Pada 2026-12-24 port 5433 dipakai cluster proyek lain (`OPEN-SOURCE\.tools\joomla\pg-data`) dan `.pgtest` mati. Suite menjalankan `DROP SCHEMA`, jadi jangan menjalankannya sebelum perintah ini mencetak folder `.pgtest`:

```powershell
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -w -h 127.0.0.1 -p 5433 -U postgres -d qris_test -Atc "show data_directory"
```

Bila port 5433 terpakai, nyalakan `.pgtest` di 5434 dan pakai port itu di `TEST_DATABASE_URL`. Jangan menghentikan cluster proyek lain.

```powershell
Start-Process "C:\Program Files\PostgreSQL\18\bin\pg_ctl.exe" -ArgumentList '-D','"C:\MY FOLDER\QRIS-TRACKING\.pgtest"','-o','"-p 5434"','start' -WindowStyle Hidden
```

```powershell
python test_contract_webhook.py                                 # Python, SQLite
$env:TEST_DATABASE_URL = "<url cluster uji>"; python test_contract_webhook.py   # Python, Postgres
npm --prefix ..\web run build
$env:QT_SERVER_CMD = "node .next/standalone/server.js"; $env:QT_SERVER_CWD = "../web"; python test_contract_webhook.py   # Next.js
Remove-Item Env:QT_SERVER_CMD, Env:QT_SERVER_CWD, Env:TEST_DATABASE_URL
```

Lolos berarti baris terakhir `Semua N pemeriksaan lolos.`. N di Next.js lebih besar karena ada pemeriksaan khusus Next.js (Task 6 dan 7).

## Berkas

| Berkas | Tanggung jawab |
|---|---|
| `web/lib/outbound.ts` | POST keluar yang aman: aturan SSRF, alamat dikunci, tanpa redirect, batas waktu |
| `web/lib/webhook.ts` | Logika murni: kunci, header bertanda tangan, jadwal ulang |
| `web/lib/notify.ts` | Logika murni: teks dan tujuan notifikasi |
| `web/lib/services/dispatch.ts` | Klaim, kirim, catat hasil; percobaan pertama per event |
| `web/lib/services/retention.ts` | Sapuan retensi |
| `web/lib/cron.ts`, `web/app/api/internal/cron/route.ts` | Autentikasi dan urutan kerja cron |
| `server/test_contract_webhook.py` | Suite kontrak fase 4 |

---

### Task 1: Pekerja Python mengklaim sebelum mengirim

**Files:**
- Modify: `server/webhooks.py:154-180` (`_tick`), `server/services.py:233-248` (`refresh_device_states`)
- Test: `server/test_unit_db.py`

**Interfaces:**
- Produces: `webhooks.CLAIM_MS = 120_000`; `webhooks._claim(row) -> int | None` (nilai sewa, atau `None` bila baris sudah diambil pihak lain). Aturan klaim yang sama dipakai Next.js di Task 5.

- [ ] **Step 1: Tes yang gagal** di `test_unit_db.py`, setelah blok `_tick` yang ada, memakai `add_delivery` dan `row`:
  - `tick: baris disewa selama dikirim`: `webhooks._deliver` diganti fungsi yang mencatat `row("k1")["next_retry_at"]` lalu mengembalikan `(200, "")`; nilai tercatat `>= db.now_ms() + 100_000`, dan sesudahnya `k1` berstatus `delivered`.
  - `tick: baris yang diambil pihak lain dilewati`: `k2` dan `k3` jatuh tempo; `_deliver` pengganti, saat dipanggil untuk `k2`, menjalankan `UPDATE webhook_deliveries SET next_retry_at=<now + 120000> WHERE id='k3'`; `_deliver` hanya terpanggil untuk `k2`, dan `k3` tetap `attempts == 0`.
  - `tick: kirim ulang di tengah kiriman tidak tertimpa`: `_deliver` pengganti menjalankan `UPDATE webhook_deliveries SET status='pending', attempts=0, next_retry_at=<now> WHERE id='k4'` lalu mengembalikan `(200, "")`; sesudahnya `k4` `status == "pending"` dan `attempts == 0`.
  - `status HP: perubahan yang sudah dicatat pihak lain tidak dicatat lagi`: satu HP `online_state=1`, `last_seen_at` satu jam lalu; `services.device_online` diganti fungsi yang menjalankan `UPDATE devices SET online_state=0` lalu mengembalikan `False`; setelah `refresh_device_states`, jumlah `api_events` `device.offline` tetap 0.
  - Kembalikan semua fungsi asli setelah tiap blok.
- [ ] **Step 2: Jalankan, pastikan gagal.** Run: `python test_unit_db.py`. Expected: `GAGAL tick: baris disewa selama dikirim`.
- [ ] **Step 3: Implementasikan.** `_tick` memanggil `_claim` tepat sebelum `_deliver`, melewati baris bila `None`, dan ketiga `UPDATE` hasil ditambah syarat `AND status='pending' AND next_retry_at=<sewa>`:

```python
def _claim(row) -> int | None:
    lease = db.now_ms() + CLAIM_MS
    c = db.conn()
    cur = c.execute(
        "UPDATE webhook_deliveries SET next_retry_at=? "
        "WHERE id=? AND status='pending' AND next_retry_at=?",
        (lease, row["id"], row["next_retry_at"]))
    c.commit()
    return lease if cur.rowcount else None
```

  `refresh_device_states`: `UPDATE devices SET online_state=? WHERE id=? AND COALESCE(online_state,0)<>? AND COALESCE(last_seen_at,0)=?` (nilai `last_seen_at` dari baris yang dibaca), commit, dan `record_event` hanya bila `rowcount`. Syarat kedua mencegah event offline palsu saat HP berkontak tepat di antara baca dan tulis.
- [ ] **Step 4: Jalankan, pastikan lolos.** Run: `python test_unit_db.py`, `python test_e2e.py`, `python test_superior.py` (SQLite), lalu kedua suite terakhir dengan `TEST_DATABASE_URL`.
- [ ] **Step 5: Commit.** `git commit -m "fix(server): pekerja webhook mengklaim baris sebelum mengirim"`. Task ini berdiri sendiri supaya bisa dirilis ke server live lebih dulu.

### Task 2: Suite kontrak webhook (kebenaran dari Python)

**Files:**
- Create: `server/test_contract_webhook.py`
- Modify: `server/testdb.py` (`server_env` menambah `CRON_SECRET="rahasia-cron-uji"`; Python mengabaikannya), `scripts/run_suites.py` (`_API`, mode `nextjs`, `TEST_PORTS` tambah 8801), `scripts/test_run_suites.py`

**Interfaces:**
- Consumes: `testdb.cleanup/launch/wait_ready/execute/query/server_env/BACKEND` (port 8801, suite `contract_webhook`, berkas `test_contract_webhook.db`); pola `signed` dan `call` dari `test_contract_bayar.py`.
- Produces, dipakai ulang Task 5 sampai 7:
  - `NEXT = bool(os.environ.get("QT_SERVER_CMD"))`.
  - `cron(retensi=False) -> dict | None`: di Next.js `GET /api/internal/cron` (`?retensi=1` bila diminta) dengan `Authorization: Bearer rahasia-cron-uji`, wajib 200, mengembalikan JSON. Di Python: subproses dengan env `testdb.server_env(...)` yang menjalankan `webhooks._tick()` lalu `services.refresh_all_device_states()`, dan `maintenance.sweep_retention()` bila `retensi`.
  - `Penerima`: `ThreadingHTTPServer` di port acak. `hits(path)` mengembalikan daftar `{headers (kunci huruf kecil), body (bytes), t}`. Balasan menurut path: berawalan `/ok`, `/discord`, atau `/slack` 200; `/gagal` 500; `/pindah` 302 ke `/tujuan`; `/diam` tidur 20 detik; `/lambat` tidur 0,5 detik lalu 200; `/lama` tidur 3 detik lalu 200; `/ganti` memakai status yang bisa diubah tes.
  - `kirim_db(id, url, payload=None, endpoint_id=None, merchant="m_wh", attempts=0, due=None)`: `INSERT` baris `webhook_deliveries` `pending`; `payload` bawaan `{"id": "evt_<id>", "type": "payment.paid"}`; `due` bawaan sekarang.
  - `tunggu(fungsi, detik=10) -> bool`: ulangi tiap 0,1 detik. Semua hasil kiriman diperiksa lewat `tunggu`, tidak langsung setelah `cron()`: server Python yang diuji punya pekerja sendiri (tiap 2 detik), dan satu `_tick` hanya mengambil 20 baris.
  - `ttd(secret, wid, ts, body) -> str`: tanda tangan `v1,...` dihitung ulang di suite tanpa mengimpor `webhooks`.

- [ ] **Step 1: Tulis data awal** lewat `testdb.execute`:
  - `m_wh`: endpoint `ep_semua` (`/ok-semua`, `events='*'`, `secret='whsec_' + b64(32 byte)`), `ep_saring` (`/ok-saring`, `events='payment.expired, payment.cancelled'`), `ep_rotasi` (`/ok-rotasi`, `secret_prev` berlaku satu jam lagi), `ep_basi` (`/ok-basi`, `secret_prev_expires=now-1`), `webhook_secret='polos'`, `discord_webhook_url`, `slack_webhook_url`.
  - `m_lama`: tanpa endpoint, `webhook_url` `/ok-lama`, `webhook_secret='whsec_a'` (base64 rusak). `m_kosong`: tanpa endpoint, `webhook_url` `/ok-kosong`, `webhook_secret=NULL`.
  - `m_hp`: endpoint `/ok-hp` untuk semua event, `discord_webhook_url` `/discord-hp`, HP `h_mati` (`name='HP Kasir'`, `online_state=0`, `last_seen_at` satu jam lalu) dan `h_nama` (`name=NULL`, sama).
  - Tiap merchant punya HP aktif `d_<merchant>` (`secret=b"k"*32`, kecuali `m_hp`), API key tiga scope mode live dan uji, dan tagihan `pending` ber-nominal unik. HP `d_*` diisi `online_state=1` dan `last_seen_at` sekarang, supaya `device.online` tidak muncul di tengah pemeriksaan. Jumlah hit selalu dihitung per `payload.type`.
- [ ] **Step 2: Tulis pemeriksaan, berurutan per bagian.** Bagian A dan B tidak memanggil `cron()` sebelum kiriman yang diperiksa tiba.

  **A. Percobaan pertama**
  - `lunas terkirim`: event HP `id.dana` melunasi tagihan `m_wh`; dalam 10 detik tepat satu hit `/ok-semua`; `payload.type == "payment.paid"`, `payload.data.invoice.id` benar, `payload.id` ada di `api_events`.
  - `header kiriman`: `content-type` `application/json`, `user-agent` `QRISTrack-Webhooks/1`, `webhook-id == payload.id`, `webhook-timestamp` selisih paling banyak 10 detik, `webhook-signature == ttd(...)`, `x-kq-timestamp` sama, `x-kq-signature` = HMAC-SHA256 heksa atas `"{ts}." + body` dengan secret apa adanya, `content-length` ada dan `transfer-encoding` tidak ada, body sama persis dengan kolom `payload`.
  - `baris delivered`: `status "delivered"`, `status_code 200`, `attempts 1`, `error ""`, `delivered_at` dalam 10 detik terakhir.
  - `saring event`: `/ok-saring` tidak menerima `payment.paid`; setelah `POST /api/v2/invoices/{id}/cancel` menerima tepat satu `payment.cancelled`.
  - `rotasi secret`: `/ok-rotasi` membawa dua tanda tangan dipisah spasi, urut baru lalu lama; `/ok-basi` satu.
  - `webhook_url lama`: `/ok-lama` diterima dengan kunci `b"whsec_a"`, `endpoint_id` NULL. `secret kosong`: `/ok-kosong` ditandatangani kunci kosong.
  - `mode uji`: simulasi tagihan uji `m_wh` mengirim `payment.paid` dengan `livemode False`.
  - `batch 50`: satu `POST /v1/listener/events` berisi 50 event tak cocok ber-nominal berbeda: 200, dan `/ok-semua` menerima 50 `payment.unmatched` dengan `webhook-id` berbeda; semua barisnya `delivered`.

  **B. Notifikasi**
  - `Discord lunas` dan `Slack lunas`: isi tepat `{"content": teks}` dan `{"text": teks}` dengan `teks = "\U0001F4B0 Lunas Rp10.001 \u2014 ORD-1"` (`reference_id='ORD-1'`, `payable` 10001). `rujukan`: tanpa `reference_id` memakai keterangan; tanpa keduanya memakai 8 karakter pertama id.
  - `mode uji juga diberi tahu`. `tanpa notifikasi`: batal dan tak cocok tidak menambah hit `/discord`.
  - `kanal gagal tidak mengganggu`: `discord_webhook_url` diubah ke `/gagal`: webhook tetap `delivered`, Slack tetap terkirim, `/gagal` hanya sekali kena.

  **C. Coba ulang** (`kirim_db`, lalu `cron()`)
  - `gagal 500`: `pending`, `status_code 500`, `attempts 1`, `error "HTTP 500"`, `next_retry_at` 55 sampai 65 detik dari sekarang. `302 tidak diikuti`: `status_code 302`, `error "HTTP 302"`, `/tujuan` tanpa hit.
  - `koneksi ditolak`: `http://127.0.0.1:1/`: `status_code 0`, `error` tidak kosong dan paling panjang 200.
  - `waktu habis`: `/diam` dikirim di awal bagian C dari thread sendiri; `status_code 0`, `"timed out" in error.lower()`, tercatat 14 sampai 25 detik setelah mulai.
  - `jadwal penuh`: untuk n = 0..8, set `attempts=n` dan jatuh tempo; setelah kiriman ke `/gagal`, `attempts == n+1`; untuk n < 8 jedanya `JEDA[n]` detik dengan toleransi 5 (`JEDA` konstanta suite), untuk n = 8 `status "failed"`.
  - `pulih`: `/ganti` 500 lalu 200: `delivered`, `error ""`. `belum jatuh tempo`: jatuh tempo satu jam lagi, tidak dikirim.
  - `payload bukan JSON`: `webhook-id` = id baris. `endpoint terhapus`: `endpoint_id='hilang'` ditandatangani secret merchant.
  - `antrean 45`: 45 baris ke `/ok-antre`: masing-masing tepat sekali, semua `delivered`.

  **D. Penjaga SSRF** (tiap baris: `status_code 0`, `attempts 1`, `error` tepat seperti ini)
  - `alamat privat ditolak`: `https://10.0.0.5/`, `https://169.254.169.254/latest`, `https://100.64.0.1/`, `https://[fd00::1]/`, `https://224.0.0.1/`.
  - `hanya HTTPS yang diizinkan`: `http://10.0.0.5/`. `skema tidak didukung`: `ftp://contoh.id/`. `DNS gagal`: `https://tidak-ada.invalid/`.

  **E. HP offline**
  - `h_mati` dan `h_nama` diset `online_state=1`, lalu `cron()`: tepat satu `device.offline` per HP, `online_state 0`, `/ok-hp` menerima keduanya, `/discord-hp` berisi `"\u26a0\ufe0f HP listener offline: HP Kasir"` dan versi 8 karakter id untuk `h_nama`. `cron()` lagi: tidak bertambah.
  - `sapuan bersamaan`: set ulang, lalu 4 `cron()` paralel: tetap satu event per HP.

  **F. Retensi**: data dan harapan sama dengan `test_e2e.py:1376-1440` (31 hari, 8 hari, 91 hari, 181 hari; baris `pending` tua dan `contact_messages` tetap ada), lewat `cron(retensi=True)`.

  **G. Tanpa dobel**
  - `banyak pekerja satu kiriman`: 30 baris ke `/lambat`, 4 `cron()` paralel: tiap `webhook-id` tepat satu hit, semua `attempts == 1`.
  - `sewa dihormati`: baris jatuh tempo 100 detik lagi tidak dikirim. `sewa habis dikirim ulang`: jatuh tempo diubah ke masa lalu, terkirim.
  - `kirim ulang di tengah kiriman`: baris ke `/lama`; satu detik setelah hit pertama jalankan SQL replay Python (`status='pending', attempts=0, next_retry_at=<now>`); akhirnya dua hit, `delivered`, `attempts == 1`.

- [ ] **Step 3: Jalankan di Python SQLite dan Postgres.** Expected: keduanya `Semua N pemeriksaan lolos.` dengan N sama, tiga kali berturut-turut.
- [ ] **Step 4: Buktikan suite menangkap dobel.** `git show origin/main:server/webhooks.py > server/webhooks.py`, jalankan di Postgres, Expected: `GAGAL banyak pekerja satu kiriman`; lalu `git checkout -- server/webhooks.py`. Catat hasilnya di pesan commit.
- [ ] **Step 5: Daftarkan suite** setelah `test_contract_api.py` di `_API` dan mode `nextjs`; sesuaikan pemeriksaan `mode nextjs: kontrak dan API v2`. Run: `python scripts/test_run_suites.py`.
- [ ] **Step 6: Commit.** `git commit -m "test(kontrak): suite webhook, notifikasi, dan tugas terjadwal dari server Python"`.

### Task 3: POST keluar yang aman (`outbound.ts`)

**Files:**
- Create: `web/lib/outbound.ts`, `web/lib/outbound.test.ts`
- Modify: `server/test_vektor_web.py`, `web/lib/vektor-python.json` (hasil generator), `web/vitest.config.ts` (ambang `penuh`)

**Interfaces:**
- Produces:
  - `type OutResult = { kind: "ok" | "rejected" | "blocked" | "network"; status: number; error: string }`. `ok`: `error ""`; `rejected`: `error "HTTP <status>"`; `blocked`: status 0, alasan `_url_blocked`; `network`: status 0, teks paling panjang 200 code point.
  - `ipBlocked(ip: string): boolean`
  - `urlBlocked(url: string, env?: Record<string, string | undefined>): string`: bagian yang tidak butuh DNS (skema, loopback, HTTPS, IP literal); `""` bila boleh. URL tak terbaca: `"URL tidak valid"`.
  - `postOut(url: string, body: string, headers: Record<string, string>, timeoutMs: number, resolve?: typeof dns.lookup): Promise<OutResult>`: tidak pernah melempar.

- [ ] **Step 1: Tambah vektor** di `test_vektor_web.py`:
  - `ssrf`: `{"url", "lokal", "hasil": webhooks._url_blocked(url)}` dengan `ALLOW_LOCAL_WEBHOOKS` mati dan hidup, untuk `http` dan `https` ke `127.0.0.1`, `localhost`, `[::1]`, plus `http://8.8.8.8/`, `https://8.8.8.8/`, `ftp://8.8.8.8/`, `https://127.0.0.2/`, `https://10.0.0.5:8443/x`.
  - `ip_blokir`: `{"ip", "blokir"}` lewat `_url_blocked("https://<ip>/") != ""` untuk alamat pertama dan terakhir tiap jaringan `_private_networks` dan `_private_networks_exceptions` IPv4 dan IPv6 di modul `ipaddress`, `100.64.0.0`, `100.127.255.255`, `100.128.0.0`, `198.18.0.0`, `198.19.255.255`, `224.0.0.1`, `ff02::1`, `8.8.8.8`, `2001:4860:4860::8888`, `::ffff:10.0.0.1`, `::ffff:8.8.8.8`. Loopback dilewati (sudah di `ssrf`).
  - Run: `python test_vektor_web.py --tulis` lalu tanpa argumen. Expected: `Semua 13 pemeriksaan lolos.`
- [ ] **Step 2: Tes yang gagal** di `outbound.test.ts`:
  - Tiap entri `ssrf` dan `ip_blokir`.
  - Terhadap server HTTP lokal dengan `ALLOW_LOCAL_WEBHOOKS=1`: 200 menjadi `{kind: "ok", status: 200, error: ""}` dan server melihat body UTF-8 utuh dengan `content-length`; 500 menjadi `rejected`, `HTTP 500`; 302 menjadi `rejected`, `HTTP 302`, tujuan tidak dihubungi.
  - `timeoutMs` 300 terhadap server diam: `network`, `error` memuat `timed out`, selesai di bawah 2 detik. Server yang menutup koneksi tanpa menjawab, dan yang menjawab `101 Switching Protocols`: `network`, selesai di bawah 2 detik.
  - `http://localhost:1/`: `network` dengan `error` memuat `ECONNREFUSED` (galat gabungan dua alamat berpesan kosong, jadi kodenya yang dipakai).
  - `resolve` palsu untuk `https://contoh.id/`: `[10.0.0.5]` dan `[8.8.8.8, 10.0.0.5]` menjadi `blocked`, `alamat privat ditolak`; galat menjadi `blocked`, `DNS gagal`; `[198.18.0.7]` dengan `timeoutMs` 300 menjadi `network` dan `resolve` terpanggil tepat sekali (alamat dikunci).
  - Header dengan karakter tidak sah: `network`, tidak melempar.
- [ ] **Step 3: Jalankan, pastikan gagal.** Run: `npm --prefix web test`.
- [ ] **Step 4: Implementasikan.** `ipBlocked` memakai dua `net.BlockList` (tolak dan pengecualian) berisi jaringan Python di atas; `::ffff:0:0/96` tidak dimasukkan karena `BlockList` sudah memetakannya ke aturan IPv4; multicast `224.0.0.0/4` dan `ff00::/8` ditolak; `198.18.0.0/15` di daftar pengecualian. `postOut` memakai `http.request` atau `https.request` dengan `agent: false`, `signal: AbortSignal.timeout(timeoutMs)`, satu `end(body)`, dan `lookup` yang memanggil `resolve` dengan `all: true` lalu menolak bila ada satu alamat terblokir. Loopback yang diizinkan melewati pemeriksaan alamat. Promise diselesaikan oleh yang pertama dari `response` (soket langsung ditutup), `error`, atau `close`. Teks jaringan: `TimeoutError: timed out` untuk batas waktu, selain itu `<name>: <message atau code>`.
- [ ] **Step 5: Jalankan** `test:coverage` dan typecheck. Expected: lolos.
- [ ] **Step 6: Commit.** `git commit -m "feat(web): POST keluar dengan penjaga SSRF dan alamat terkunci"`.

### Task 4: Tanda tangan, jadwal ulang, dan teks notifikasi

**Files:**
- Create: `web/lib/webhook.ts`, `web/lib/webhook.test.ts`, `web/lib/notify.ts`, `web/lib/notify.test.ts`
- Modify: `web/lib/py.ts` dan `web/lib/py.test.ts` (`pyB64Decode`), `server/test_vektor_web.py`, `web/lib/vektor-python.json`, `web/vitest.config.ts` (ambang `penuh` untuk dua berkas baru)

**Interfaces:**
- Consumes: `OutResult` (Task 3).
- Produces:
  - `py.ts`: `pyB64Decode(s: string): Uint8Array | null`: `base64.b64decode(s)`; berbagi inti dengan `pyB64UrlDecode`, tetapi `-` dan `_` dibuang dan teks non-ASCII menjadi `null`.
  - `webhook.ts`: `RETRY_DELAYS_S: number[]`; `signingKey(secret: string): Uint8Array`; `webhookHeaders(deliveryId: string, payload: string, secrets: string[], ts: string): Record<string, string>` (semua header `_deliver`); `type Outcome = { status: "pending" | "delivered" | "failed"; statusCode: number; attempts: number; error: string; nextRetryAt: number | null; deliveredAt: number | null }`; `outcome(attemptsBefore: number, r: OutResult, now: number): Outcome` (`nextRetryAt` `null` berarti kolom tidak diubah).
  - `notify.ts`: `type Channels = { telegram_bot_token: string | null; telegram_chat_id: string | null; discord_webhook_url: string | null; slack_webhook_url: string | null }`; `notificationText(type: string, data: object): string | null`; `notificationPosts(m: Channels, text: string): { url: string; body: string }[]` (urut Telegram, Discord, Slack).

- [ ] **Step 1: Tambah vektor**:
  - `kunci`: `{"secret", "hex": webhooks._signing_key(secret).hex()}` untuk `whsec_dW5pdA==`, `whsec_a`, `whsec_dW5pdA`, `whsec_dW5p dA==`, `whsec_ab-_cd==`, `whsec_é`, `whsec_`, `polos`, `""`.
  - `kiriman`: jalankan `webhooks._deliver` dengan `open_no_redirect`, `_url_blocked`, `_secrets_for`, dan `time.time` diganti, tangkap header `Request` (kunci huruf kecil). Kasus: satu secret, dua secret, secret kosong, payload ber-emoji, payload bukan JSON, payload JSON tanpa `id`, payload JSON berupa array.
  - Run: `python test_vektor_web.py --tulis` lalu tanpa argumen. Expected: `Semua 15 pemeriksaan lolos.`
- [ ] **Step 2: Tes yang gagal.** Tiap entri kedua vektor. `outcome`: `ok` 200 dengan `attemptsBefore` 3 menjadi `delivered`, `attempts 4`, `error ""`, `deliveredAt now`; `rejected` 500 dengan 0 menjadi `pending`, `attempts 1`, `nextRetryAt now + 60_000`; dengan 7 menjadi `now + 172_800_000`; dengan 8 menjadi `failed`, `attempts 9`, `nextRetryAt null`. `notificationText`: lunas `payable` 1234567 `referenceId "R"` menjadi `"\u{1F4B0} Lunas Rp1.234.567 \u2014 R"`; turun ke `description` lalu 8 karakter id; `payable` 0 menjadi `Rp0`; offline dan online dengan dan tanpa nama; `payment.expired` `null`. `notificationPosts`: Telegram butuh token dan chat id, URL `https://api.telegram.org/bot<token>/sendMessage`, isi `{chat_id, text}`; semua kosong menjadi `[]`.
- [ ] **Step 3: Jalankan, pastikan gagal**, lalu implementasikan. Teks disalin dari `server/notify.py:49-58`.
- [ ] **Step 4: Jalankan** `test:coverage` dan typecheck. Expected: lolos.
- [ ] **Step 5: Commit.** `git commit -m "feat(web): tanda tangan webhook, jadwal ulang, dan teks notifikasi"`.

### Task 5: Klaim, kirim, dan percobaan pertama lewat `after()`

**Files:**
- Create: `web/lib/services/dispatch.ts`
- Modify: `web/lib/services/events.ts` (`recordEvent`), `web/app/v1/listener/[...path]/route.ts` dan `web/app/api/v1/[...path]/route.ts` (`maxDuration`)

**Interfaces:**
- Consumes: `postOut` (Task 3); `webhookHeaders`, `outcome`, `notificationText`, `notificationPosts` (Task 4); `withDb`, `nowMs`.
- Produces di `dispatch.ts`:
  - `LEASE_MS = 120_000`, `BATCH = 20`.
  - `deliverDue(ids?: string[]): Promise<number>`: klaim satu kelompok baris jatuh tempo (dibatasi `ids` bila ada), kirim bersamaan, catat hasil; mengembalikan jumlah baris yang diklaim. Kegagalan satu baris tidak memengaruhi baris lain.
  - `dispatchEvent(eventId: string, merchantId: string, type: string, data: object, deliveryIds: string[]): Promise<void>`: tidak pernah melempar.
  - `logError(label: string, e: unknown): void`: `console.error` dengan URL disamarkan.

- [ ] **Step 1: Jalankan suite kontrak terhadap Next.js, pastikan gagal** di `lunas terkirim`.
- [ ] **Step 2: Implementasikan `deliverDue`.** Klaim dalam satu `withDb`, sekaligus membaca secret tiap baris (port `_secrets_for`):

```sql
WITH due AS MATERIALIZED (
  SELECT id FROM webhook_deliveries
  WHERE status = 'pending' AND next_retry_at <= $now [AND id = ANY($ids)]
  ORDER BY next_retry_at LIMIT 20 FOR UPDATE SKIP LOCKED)
UPDATE webhook_deliveries w SET next_retry_at = $now + 120000
FROM due WHERE w.id = due.id RETURNING w.*
```

  `MATERIALIZED` wajib: tanpa itu Postgres boleh menjalankan subkueri berulang dan melampaui `LIMIT`. Kirim di luar transaksi dengan `postOut(url, payload, webhookHeaders(...), 15_000)`. Catat hasil dalam `withDb` baru dengan syarat `id`, `status='pending'`, dan `next_retry_at` = sewa.
- [ ] **Step 3: Implementasikan `dispatchEvent`**: satu `withDb` memastikan `api_events` memuat `eventId` (Tabel pencegahan, baris transaksi batal) dan membaca kanal notifikasi merchant; lalu `Promise.allSettled` atas `deliverDue(deliveryIds)` (dilewati bila kosong) dan tiap `notificationPosts` (`postOut` 10 detik, `Content-Type: application/json`).
- [ ] **Step 4: Sambungkan.** `recordEvent` mengumpulkan id baris yang disisipkan lalu `after(() => dispatchEvent(...))`; komentar `shortcut:` lama dihapus. Pemanggil tidak berubah. Tambahkan `export const maxDuration = 60` di route listener dan API v1 (v2 sudah punya): Vercel menghentikan `after()` di batas itu, sedangkan satu kiriman bisa 15 detik.
- [ ] **Step 5: Jalankan** typecheck, `test:coverage`, build, lalu suite webhook terhadap Next.js. Expected: bagian A dan B lolos, gagal pertama di bagian C (route cron belum ada). Jalankan juga `test_contract_bayar.py`, `test_contract_listener.py`, `test_contract_api.py`: 92, 31, 85.
- [ ] **Step 6: Commit.** `git commit -m "feat(web): percobaan pertama webhook dan notifikasi lewat after()"`.

### Task 6: Route cron

**Files:**
- Create: `web/lib/cron.ts`, `web/lib/services/retention.ts`, `web/lib/services/retention.test.ts`, `web/app/api/internal/cron/route.ts` (`web/vercel.json` ditunda ke fase 6, Keputusan 9)
- Modify: `web/lib/services/devices.ts`, `web/vitest.config.ts` (`lib/cron.ts` dikecualikan, dijaga suite), `server/test_contract_webhook.py`

**Interfaces:**
- Consumes: `deliverDue`, `BATCH`, `logError` (Task 5); `ApiError`, `apiErrorResponse`, `json`, `unsupported`; `pyInt`, `pyStrip`.
- Produces:
  - `devices.ts`: `refreshAllDeviceStates(): Promise<void>` (port `server/services.py:251-258`, satu `withDb` per merchant; satu merchant gagal tidak menghentikan yang lain). `refreshDeviceStates` memakai `UPDATE` bersyarat yang sama dengan Task 1 dan hanya mencatat event bila satu baris berubah.
  - `retention.ts`: `retentionDays(name: string, fallback: number, env?): number | null` (port `_env_days`); `sweepRetention(now?: number): Promise<Record<string, number>>` (lima aturan `server/maintenance.py:52-59`, 1.000 baris per kelompok, paling banyak 10 kelompok per tabel, satu `withDb` per kelompok).
  - `cron.ts`: `handleCron(req: Request): Promise<Response>`.
  - Route: `GET`, `unsupported`, `dynamic = "force-dynamic"`, `maxDuration = 60`.

- [ ] **Step 1: Tes yang gagal.** `retention.test.ts`: `retentionDays` untuk tidak ada, `""`, `" 5 "`, `"0"`, `"-1"`, `"abc"` menghasilkan bawaan, bawaan, 5, `null`, `null`, bawaan. Di suite, di awal bagian C dan hanya bila `NEXT`:
  - `cron tertutup`: tanpa header, `Bearer salah`, `Bearer undefined`, `Bearer ` (kosong), dan secret tanpa `Bearer`: 401 `{"code": "unauthorized", ...}`, dan baris jatuh tempo yang disiapkan tetap `attempts 0`. `PUT` 405.
  - `cron tanpa CRON_SECRET`: `testdb.launch` kedua tidak dipakai; cukup jalankan `node .next/standalone/server.js` di port bebas acak dengan env yang sama tanpa `CRON_SECRET`: `Bearer undefined` dan `Bearer ` tetap 401.
- [ ] **Step 2: Implementasikan `handleCron`.** Bandingkan digest SHA-256 kedua nilai dengan `timingSafeEqual`; `CRON_SECRET` kosong atau tidak ada selalu 401. Lalu tiga pekerjaan lewat `Promise.allSettled`: (a) ulangi `deliverDue()` selama hasilnya `BATCH` dan belum lewat 25 detik (25 + 15 detik kelompok terakhir + 15 detik `after()` untuk notifikasi HP offline masih di bawah `maxDuration` 60); (b) `refreshAllDeviceStates()`; (c) `sweepRetention()` bila menit UTC 0 atau ada `retensi=1`. Semua berhasil: 200 `{"ok": true, "webhook": n, "retensi": {...} | null}`. Ada yang gagal: `logError` per pekerjaan dan 500 `{"code": "cron_failed", "message": "<nama pekerjaan>"}`, supaya terlihat di log Vercel; pekerjaan lain tetap selesai.
- [ ] **Step 3: Dibatalkan.** Semula membuat `web/vercel.json`; dipindah ke fase 6 (Keputusan 9).
- [ ] **Step 4: Tambah pemeriksaan campuran** di akhir bagian G, hanya bila `NEXT`: `server Python dan Next.js berbagi database`: jalankan subproses `python -c "import webhooks; webhooks.run_forever()"` dengan env suite; sisipkan 60 baris ke `/lambat`, kirim 20 event HP yang melunasi 20 tagihan, dan panggil 3 `cron()` paralel; dalam 40 detik semua 60 baris dan 20 `payment.paid` `delivered`, tiap `webhook-id` tepat satu hit per endpoint; hentikan subproses di `finally`.
- [ ] **Step 5: Jalankan** typecheck, `test:coverage`, build, lalu suite webhook terhadap Next.js tiga kali berturut-turut. Expected: `Semua N pemeriksaan lolos.` ketiganya. Lalu suite yang sama di Python SQLite dan Postgres.
- [ ] **Step 6: Commit.** `git commit -m "feat(web): route cron untuk coba ulang webhook, HP offline, dan retensi"`.

### Task 7: Status tagihan dan antrean webhook dalam satu transaksi

**Files:**
- Modify: `web/lib/services/payments.ts` (`processEvent`), `web/lib/services/invoices.ts` (`expireInvoices`, `markInvoicePaid`, `cancelInvoice`, `simulateInvoice`), `server/test_contract_webhook.py`

**Interfaces:**
- Consumes: `recordEvent(tx, ...)` (Task 5). Tanda tangan kelima fungsi tidak berubah.

- [ ] **Step 1: Tes yang gagal**, bagian H suite, hanya bila `NEXT`: `gagal mencatat event tidak menghilangkan webhook`: `ALTER TABLE api_events RENAME TO api_events_x`; event HP yang cocok dengan tagihan: 500, tagihan tetap `pending`, `events` tidak memuat event itu; kembalikan nama tabel di `finally`; kirim event yang sama lagi: `outcome "paid"`, tepat satu `payment.paid`, satu hit webhook. Hal yang sama untuk batal lewat API v2: 500 dan tetap `pending`, lalu 200.
- [ ] **Step 2: Jalankan, pastikan gagal.** Expected: tagihan sudah `paid` setelah 500.
- [ ] **Step 3: Implementasikan.** Pindahkan `recordEvent` ke dalam `withDb` yang mengubah status. `expireInvoices`: baca id yang lewat waktu, lalu satu `withDb` per tagihan (`UPDATE ... AND status='pending' RETURNING *`, `recordEvent` hanya bila ada baris), supaya kunci tetap singkat. Komentar "commit Python" di `processEvent` diganti dengan alasan Keputusan 4.
- [ ] **Step 4: Jalankan** typecheck, build, lalu kelima suite kontrak dan `test_api_v2.py` terhadap Next.js. Expected: dasar 13, listener 31, bayar 92, api 85, api_v2 40, webhook semua lolos.
- [ ] **Step 5: Commit.** `git commit -m "fix(web): status tagihan dan antrean webhook dalam satu transaksi"`.

### Task 8: Dokumen dan verifikasi akhir

**Files:**
- Modify: `web/README.md`, `docs/superpowers/specs/2026-12-19-migrasi-nextjs-design.md`

- [ ] **Step 1: `web/README.md`**: bagian Fase 4 (apa yang pindah, tabel pencegahan dobel dan hilang secara ringkas, Keputusan 10), suite di port 8801 dan jumlah pemeriksaannya, env `CRON_SECRET` (acak, minimal 16 karakter), `ALLOW_LOCAL_WEBHOOKS` (jangan pernah di Vercel), `RETENTION_*_DAYS`, cara memanggil cron sendiri di luar Vercel, dan peringatan memeriksa `show data_directory` sebelum menjalankan suite. Hapus kalimat fase 2 yang menunda notifikasi ke fase 4.
- [ ] **Step 2: Urutan aman berbagi database**, di README yang sama: (1) merge, (2) pemilik menjalankan ulang server Python live dengan kode Task 1, (3) baru Next.js boleh memakai skema `qris`. Tanpa langkah 2, webhook bisa dobel.
- [ ] **Step 3: Spec**: Keputusan 3 (pekerja Python kini mengklaim; syarat berbagi skema), Keputusan 9 (sewa `next_retry_at`, bukan kunci yang ditahan), baris fase 4 dengan pagar "`test_contract_webhook.py` lolos di Python SQLite, Python Postgres, dan Next.js", baris fase 5 menambah tombol tes notifikasi, tes webhook, dan "Kirim ulang", serta kalimat "Fase 1, 2, dan 3 sudah punya rencana rinci" menjadi 1 sampai 4.
- [ ] **Step 4: Verifikasi penuh.** Semua harus lolos:
  - `npm --prefix web run typecheck`, `npm --prefix web run test:coverage` dengan `TEST_DATABASE_URL`, `npm --prefix web run build`
  - `python scripts/run_suites.py --mode sqlite`: `test_db_compat.py` memakai port 8795, jadi di lokal jalankan suite lain lewat `--only`
  - `python scripts/run_suites.py --mode postgres` dengan `--only` untuk semua suite kecuali `test_db_compat.py`
  - `python scripts/run_suites.py --mode nextjs`
  - `ruff check .` dan `python scripts/check_em_dash.py main`
- [ ] **Step 5: Commit.** `git commit -m "docs(web): fase 4 webhook, notifikasi, dan tugas terjadwal"`.
