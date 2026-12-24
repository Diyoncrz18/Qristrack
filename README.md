<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="branding/logo-dark.svg">
    <img src="branding/logo.svg" width="96" alt="Logo QRISTrack">
  </picture>
</p>

<h1 align="center">QRISTrack</h1>

<p align="center">
  Deteksi pembayaran QRIS otomatis dari notifikasi aplikasi merchant di HP.<br>
  Open-source dan self-hosted, tanpa API bank dan tanpa biaya payment gateway per transaksi.
</p>

<p align="center">
  <a href="https://github.com/Diyoncrz18/Qristrack/actions/workflows/ci.yml"><img src="https://github.com/Diyoncrz18/Qristrack/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <a href="https://github.com/Diyoncrz18/Qristrack/actions/workflows/codeql.yml"><img src="https://github.com/Diyoncrz18/Qristrack/actions/workflows/codeql.yml/badge.svg?branch=main" alt="CodeQL"></a>
  <a href="https://github.com/Diyoncrz18/Qristrack/actions/workflows/security.yml"><img src="https://github.com/Diyoncrz18/Qristrack/actions/workflows/security.yml/badge.svg?branch=main" alt="Keamanan"></a>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/tangkapan-layar/sampul-dark.jpg">
    <img src="docs/tangkapan-layar/sampul-light.jpg" width="100%" alt="Dasbor QRISTrack di desktop menampilkan daftar tagihan berstatus Menunggu dan Lunas, berdampingan dengan halaman bayar di HP pelanggan yang menampilkan Pembayaran diterima">
  </picture>
</p>

## Cara kerja

1. Aplikasi Android QRISTrack di HP merchant membaca notifikasi pembayaran
   dari aplikasi merchant (GoPay Merchant, Shopee Partner, DANA Bisnis, BCA,
   Livin', BRI, BSI, Grab, dan lainnya).
2. Server mengekstrak nominalnya dan mencocokkannya dengan tagihan yang
   menunggu (nominal + kode unik).
3. Bila cocok, tagihan lunas, halaman bayar langsung menampilkan status
   lunas, dan webhook terkirim ke sistem merchant.

Dana tidak pernah melewati QRISTrack: server hanya membaca teks notifikasi.

## Alur pembayaran

Satu tagihan diikuti dari dibuat sampai lunas. Kolom kiri adalah dasbor merchant
di desktop, kolom kanan adalah yang dilihat pelanggan di HP.

<table>
  <tr>
    <td width="72%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/tangkapan-layar/desktop-tagihan-detail-dark.jpg">
        <img src="docs/tangkapan-layar/desktop-tagihan-detail-light.jpg" width="100%" alt="Halaman Detail Tagihan di desktop: total bayar Rp48.499, status Menunggu, dan QR dinamis">
      </picture>
    </td>
    <td width="28%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/tangkapan-layar/hp-bayar-menunggu-dark.jpg">
        <img src="docs/tangkapan-layar/hp-bayar-menunggu-light.jpg" width="100%" alt="Halaman bayar di HP pelanggan: Rp48.499, status Menunggu, hitung mundur, dan QR">
      </picture>
    </td>
  </tr>
  <tr>
    <td valign="top"><b>1. Kasir membuat tagihan.</b> Nominal Rp48.000 diberi kode unik 499, jadi total bayarnya Rp48.499. QR dinamis langsung siap dipindai, atau tautan halaman bayar dikirim ke pelanggan.</td>
    <td valign="top"><b>2. Pelanggan membayar.</b> Halaman bayar menampilkan total, QR, dan sisa masa berlaku.</td>
  </tr>
  <tr>
    <td valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/tangkapan-layar/desktop-notifikasi-dark.jpg">
        <img src="docs/tangkapan-layar/desktop-notifikasi-light.jpg" width="100%" alt="Riwayat Notifikasi Pembayaran: notifikasi DANA Rp48.499 diterima, hasil Lunas">
      </picture>
    </td>
    <td valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/tangkapan-layar/hp-bayar-lunas-dark.jpg">
        <img src="docs/tangkapan-layar/hp-bayar-lunas-light.jpg" width="100%" alt="Halaman bayar di HP pelanggan berubah menjadi Lunas: Pembayaran diterima, terima kasih">
      </picture>
    </td>
  </tr>
  <tr>
    <td valign="top"><b>3. Notifikasi dicocokkan.</b> HP merchant meneruskan notifikasi "Rp48.499 diterima" dari aplikasi DANA. Server menemukan tagihan yang menunggu dengan nominal persis itu dan menandainya lunas.</td>
    <td valign="top"><b>4. Lunas otomatis.</b> Halaman bayar berubah sendiri tanpa dimuat ulang. Bila URL webhook diisi, sistem merchant ikut diberi tahu.</td>
  </tr>
</table>

## Tampilan dasbor

Dasbor yang sama dipakai di desktop dan HP. Di layar kecil menu pindah ke tab
bawah, dan daftar tagihan berubah menjadi kartu yang mudah dibaca sambil
melayani pelanggan.

<table>
  <tr>
    <td width="64%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/tangkapan-layar/desktop-dasbor-dark.jpg">
        <img src="docs/tangkapan-layar/desktop-dasbor-light.jpg" width="100%" alt="Dasbor desktop: pendapatan 7 hari, grafik pendapatan 14 hari, dan ringkasan notifikasi 30 hari">
      </picture>
    </td>
    <td width="18%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/tangkapan-layar/hp-dasbor-dark.jpg">
        <img src="docs/tangkapan-layar/hp-dasbor-light.jpg" width="100%" alt="Dasbor di HP dengan tab bawah Dasbor, Tagihan, QRIS, Perangkat, Menu">
      </picture>
    </td>
    <td width="18%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/tangkapan-layar/hp-tagihan-dark.jpg">
        <img src="docs/tangkapan-layar/hp-tagihan-light.jpg" width="100%" alt="Daftar tagihan di HP dalam bentuk kartu dengan status Menunggu dan Lunas">
      </picture>
    </td>
  </tr>
  <tr>
    <td valign="top"><b>Dasbor desktop.</b> Pendapatan, tren 14 hari, hasil notifikasi, dan status HP listener dalam satu layar.</td>
    <td valign="top"><b>Dasbor di HP.</b></td>
    <td valign="top"><b>Tagihan di HP.</b></td>
  </tr>
</table>

<sub>Semua tangkapan layar memakai data demo fiktif (merchant "Kopi Senja") dari
server lokal. Gambar mengikuti tema terang atau gelap GitHub Anda.</sub>

## Isi repo

| Folder | Isi |
|---|---|
| `server/` | Server Python (stdlib): dashboard merchant, API, webhook. SQLite bawaan, Postgres/Supabase opsional. |
| `android/` | Aplikasi Android QRISTrack (Kotlin + Jetpack Compose, Android 8.0 ke atas). |
| `sdk/` | SDK PHP dan Node satu berkas, plugin WooCommerce. |
| `mcp/` | Server MCP untuk asisten AI. |
| `scripts/` | Skrip backup Supabase. |
| `branding/` | Logo QRISTrack. |
| `docs/` | Panduan integrasi, catatan rencana pengembangan, dan tangkapan layar README. |
| `docs-site/` | Situs dokumentasi statis (HTML biasa, tanpa build). |
| `poc/` | PoC awal, referensi protokol. |

Desain protokol lengkap ada di `BLUEPRINT.md`.

Dokumentasi lengkap ada di `docs-site/` dan disajikan server QRISTrack di
`/panduan/` (misalnya `http://localhost:8791/panduan/`), juga tertaut dari menu
Panduan di dashboard. Folder ini bisa pula disajikan terpisah oleh hosting statis
seperti GitHub Pages.

## Quickstart (Docker)

```bash
cp .env.example .env        # sesuaikan ALLOW_REGISTRATION
docker compose up -d --build
```

**Upgrade dari versi lama (sekali saja).** Image sekarang berjalan sebagai user
non-root (uid 10001). Volume `qris-data` yang dibuat versi lama dimiliki root,
sehingga server tidak bisa menulis `/data`. Setelah `git pull`, hentikan server lebih dulu (agar proses root lama tidak membuat berkas baru milik root), lalu jalankan:

```bash
docker compose stop server
docker compose run --rm --no-deps --user 0 server chown -R 10001:10001 /data
docker compose up -d --build
```

Instalasi baru tidak perlu langkah ini.

Buka `http://localhost:8791`, daftar akun merchant, lalu:

1. **QRIS**: tambahkan payload QRIS statis Anda (dari aplikasi merchant).
2. **Perangkat**: buat kode pairing, masukkan di aplikasi QRISTrack.
3. **Tagihan**: buat tagihan, tampilkan QR dinamis ke pelanggan.
4. **Pengaturan**: isi URL webhook dan salin API key untuk POS/website.

Setelah akun pertama dibuat, pendaftaran otomatis tertutup
(`ALLOW_REGISTRATION` bawaan `0`; akun pertama selalu boleh dibuat
walau `0` selama database masih kosong). Set `ALLOW_REGISTRATION=1`
di `.env` hanya bila Anda memang ingin pendaftaran terbuka.

## Quickstart (tanpa Docker)

```bash
cd server
DB_PATH=/var/lib/qris/app.db python3 main.py     # port 8791
python3 test_e2e.py                              # uji end-to-end
```

## Pengujian

Semua suite dijalankan oleh satu runner, sama seperti di CI:

```bash
pip install -r server/requirements.txt -r requirements-dev.txt
python scripts/run_suites.py --mode sqlite     # server, kontrak, SDK, MCP
```

Mode `postgres` dan `nextjs` butuh database uji kosong lewat
`TEST_DATABASE_URL` (jangan pakai database produksi). Mode `nextjs` juga
butuh `npm --prefix web ci && npm --prefix web run build` lebih dulu.
Mode `sqlite` juga butuh Node 24 dan PHP 8.3 (dengan curl) di PATH untuk suite SDK.
Setiap PR ke `main` menjalankan workflow `ci.yml` (tes, lint, cakupan,
build Android dan Docker) dan `security.yml` (audit dependensi, gitleaks,
Trivy); CodeQL berjalan lewat `codeql.yml`.

## Aplikasi Android

Butuh JDK 17 atau lebih baru dan Android SDK platform 37.1. Dari folder `android`:

```bash
./gradlew assembleDebug    # APK: app/build/outputs/apk/debug/app-debug.apk
```

Setelah APK terpasang di HP merchant:

1. Isi alamat server (`https://…`), lalu ketik atau pindai kode pairing dari
   menu **Perangkat** di dashboard.
2. Aktifkan **akses notifikasi** untuk QRISTrack dan izinkan baterai tanpa
   batas. Halaman Kesehatan Perangkat di aplikasi memandu langkahnya.
3. Untuk DANA Bisnis, notifikasi "Pembayaran Masuk" dibaca dengan parser
   ketat: hanya teks yang memuat kata uang masuk yang dihitung.

Detail fitur dan izin ada di `android/README.md`.

## Logo

Logo QRISTrack berupa kode QR 21×21 modul dengan pola penyelaras hijau
(`branding/logo.svg`, versi latar gelap `branding/logo-dark.svg`). Versi kecilnya, tiga penanda sudut dan penyelaras,
dipakai untuk favicon, header dashboard, dan ikon notifikasi Android.

| Warna | Hex |
|---|---|
| Hitam | `#0F172A` |
| Hijau | `#16A34A` |
| Hijau terang (latar gelap) | `#4ADE80` |

## API

### Aplikasi listener (HMAC)

Semua request selain pairing ditandatangani:

```
X-KQ-Device:    <deviceId>
X-KQ-Timestamp: <unix detik>
X-KQ-Signature: hex(HMAC-SHA256(secret, timestamp + "\n" + METHOD + "\n" + path + "\n" + body))
```

Server menolak timestamp di luar ±300 detik dan signature yang pernah
dipakai (anti-replay). Endpoint: `POST /v1/listener/pair`,
`POST /v1/listener/events` (batch maks 50 / 48 KiB),
`POST /v1/listener/heartbeat`, `POST /v1/listener/check`,
`GET|POST /v1/listener/invoices`,
`POST /v1/listener/invoices/{id}/mark-paid`. Detail di `BLUEPRINT.md` §3.

### POS / website merchant (API key)

**REST API v2 (disarankan)** mengikuti standar modern: OpenAPI 3.1,
error RFC 9457 (`application/problem+json`), `Idempotency-Key`,
cursor pagination, ETag/`If-None-Match`, dan rate limit 120/menit.
Dokumentasi interaktif (Swagger UI) di **`/api/docs`**, spesifikasi
mesin di **`/api/v2/openapi.json`**. Autentikasi: header `X-API-Key`
atau `Authorization: Bearer <key>`.

```bash
curl -X POST https://server-anda/api/v2/invoices \
  -H "X-API-Key: qris_…" -H "Content-Type: application/json" \
  -H "Idempotency-Key: order-123" \
  -d '{"amount": 50000, "description": "Order #123"}'
# -> 201 Created, Location: /api/v2/invoices/<id>
# {"id":"…","amount":50000,"unique_code":1,"payable":50001,"currency":"IDR",
#  "status":"pending","qr_string":"000201…","expires_at":"…Z",…}

curl "https://server-anda/api/v2/invoices?limit=20&status=pending" -H "X-API-Key: qris_…"
curl https://server-anda/api/v2/invoices/<id> -H "X-API-Key: qris_…" -H "If-None-Match: <etag>"
curl -X POST https://server-anda/api/v2/invoices/<id>/cancel -H "X-API-Key: qris_…"
```

API v1 lama tetap tersedia untuk kompatibilitas:

```bash
curl -X POST https://server-anda/api/v1/invoices \
  -H "X-API-Key: qris_…" -H "Content-Type: application/json" \
  -d '{"amount": 50000, "description": "Order #123"}'
# -> {"payment": {"id": "…", "payable": 50001, "qrString": "000201…", …}}
```

### Webhook & Events API

Webhook memakai format **Standard Webhooks** (header `webhook-id`,
`webhook-timestamp`, `webhook-signature`), sampai 5 endpoint per akun
dengan secret `whsec_…` dan filter event sendiri, rotasi secret dengan
masa tenggang 24 jam, retry ±3 hari. Event: `payment.paid`,
`payment.expired`, `payment.cancelled`, `payment.unmatched`,
`device.online`, `device.offline`.

```json
{"id":"evt_…","type":"payment.paid","livemode":true,"created_at":"2026-12-01T09:31:12Z","data":{"invoice":{"id":"…","payable":50001,"status":"paid",…}}}
```

Verifikasi: `webhook-signature = "v1," + base64(HMAC-SHA256(key, id + "." + timestamp + "." + body))`,
key = base64-decode(secret tanpa awalan `whsec_`). Header legacy `X-KQ-*`
juga dikirim. Log + diagnosis pengiriman ada di dashboard menu Log Webhook.

Tanpa URL publik: `GET /api/v2/events?after=<evt_id>&types=payment.paid&wait=30`
(long-poll, event disimpan 30 hari).

Fitur API v2 lain: API key berscope + mode uji (`qris_test_…`, endpoint
`simulate`), `reference_id`, `expires_in_minutes`, `require_detection`,
`expected_nmid`, halaman bayar hosted (`pay_url`), `GET /api/v2/qris`,
`GET /api/v2/devices`, pesan error dwibahasa (`Accept-Language: en`).
Dokumentasi lengkap di dashboard menu **Dokumentasi API** dan Swagger UI
di `/api/docs`. SDK satu berkas: `sdk/php/QrisListener.php`,
`sdk/node/qris-listener.js`, plugin WooCommerce di `sdk/wordpress/`.
Server **MCP** untuk asisten AI ada di `mcp/` (8 alat: buat/cek tagihan,
simulasi mode uji, perangkat, event); lihat `mcp/README.md`.

### Keunggulan tambahan (di atas paritas)

- **Template parser per aplikasi** (menu Parser): pola regex membaca
  nominal bisa diperbaiki dari dashboard bila format notifikasi aplikasi
  merchant berubah, tanpa update APK. Dilengkapi alat uji tempel-teks.
- **Paket aplikasi tambahan**: daftarkan package e-wallet lain di
  Pengaturan; HP listener langsung memantaunya lewat config server.
- **Link bayar** (menu Link Bayar): URL publik `/l/{slug}` untuk dibagikan
  di WhatsApp/Instagram; pembeli mengisi nominal lalu diarahkan ke QRIS.
- **Rotasi QRIS round-robin**: invoice digilir ke beberapa QRIS agar
  beban/limit terbagi.
- **Notifikasi Telegram/Discord/Slack** untuk pembayaran lunas dan HP
  listener offline/online (Pengaturan, ada tombol tes).
- **Analitik**: grafik pendapatan 14 hari, konversi 30 hari, rata-rata
  transaksi, uptime HP listener, ekspor CSV.
- **Cocokkan manual**: pembayaran unmatched bisa dipasangkan ke tagihan
  pending dari menu Notifikasi.
- **Replay webhook** + tombol tes kirim per endpoint di Log Webhook.
- **Branding halaman bayar**: warna merek + logo sendiri.

## Keamanan & catatan

- Letakkan server di belakang HTTPS (reverse proxy) untuk produksi,
  karena aplikasi Android memin host API-nya. `docker-compose.yml` mengikat
  port hanya ke `127.0.0.1:8791`, jadi reverse proxy adalah
  satu-satunya pintu publik. Password disimpan PBKDF2-SHA256,
  sesi cookie HttpOnly + CSRF, login dibatasi 5 percobaan/5 menit.
- URL webhook/notifikasi ke alamat privat dan loopback ditolak
  penjaga SSRF. Untuk pengembangan/uji lokal, set
  `ALLOW_LOCAL_WEBHOOKS=1`, jangan pernah di server publik.
- Server hanya membaca teks notifikasi; dana tidak pernah melewati
  layanan ini. QRIS dinamis dibuat dengan menyisipkan nominal ke payload
  QRIS statis milik merchant sendiri (EMVCo tag 54 + CRC16 ulang).
- Format notifikasi aplikasi merchant bisa berubah: pola parser
  per-provider ada di `server/amount_parser.py` dan dirancang bisa
  diperbarui dari server.

## Backup, restore & retensi data

**Backup otomatis.** Worker membuat backup `app.db` tiap 24 jam
(`BACKUP_INTERVAL_HOURS`, 0 = mati) memakai SQLite online backup API,
jadi aman saat server jalan. Salinan bertimestamp WIB (`app-YYYYMMDD-HHMMSS.db`)
disimpan di `BACKUP_DIR` (bawaan: folder `backups` di samping file DB,
di Docker berarti `/data/backups`), diverifikasi `PRAGMA integrity_check`,
dan dirotasi menyimpan 14 terakhir (`BACKUP_KEEP`). Manual:
`python3 server/backup.py` (buat sekarang), `--list`, `--verify FILE`.
Salin berkala ke luar server, karena backup di volume yang sama tidak
menolong bila volume hilang.

**Restore.** 1) Hentikan container (`docker compose down`).
2) Ganti `app.db` di volume dengan salinan backup (hapus juga
`app.db-wal`/`app.db-shm` lama bila ada). 3) Nyalakan lagi
(`docker compose up -d`) dan verifikasi `GET /healthz` menjawab ok
serta login dashboard bisa masuk. HP listener tidak perlu pairing
ulang karena secret perangkat ikut di dalam backup.

**Retensi.** Sapuan tiap jam menghapus baris yang lebih tua dari masa
retensi (hari; 0 = jangan hapus): `seen_signatures` 30
(`RETENTION_SEEN_SIGNATURES_DAYS`), `idempotency_keys` 7,
`webhook_deliveries` 90 (hanya status final; yang masih pending
retry tidak pernah dihapus), `events` 180, `api_events` 180.
`contact_messages` tidak dihapus otomatis (pesan manusia, volume
kecil). Penghapusan per batch agar tidak mengunci database lama.

## Mode Postgres / Supabase

Bawaan server tetap **SQLite**: tanpa `DATABASE_URL`, perilaku tidak
berubah sama sekali. Pakai Postgres bila Anda ingin database terkelola
(Supabase) dengan backup terpisah dari mesin server. Supabase hanya
mengganti database; server tetap perlu proses yang berjalan terus.

| Variabel | Fungsi |
|---|---|
| `DATABASE_URL` | `postgres://` atau `postgresql://` mengaktifkan mode Postgres. Kosong = SQLite (`DB_PATH`). |
| `DB_SCHEMA` | Nama skema, bawaan `qris` (huruf kecil, angka, `_`; maks 63). Di Postgres biasa dibuat otomatis bila belum ada; di Supabase role `qris_app` tidak bisa membuatnya, jadi buat di langkah SQL di bawah. |
| `DB_POOL_MAX` | Maks koneksi pool, bawaan `10`. |

Pasang dependensi (hanya perlu untuk mode Postgres; image Docker sudah
memasangnya): `pip install -r server/requirements.txt`.
`db.init()` membuat 17 tabel dengan RLS aktif dan mencabut hak
`anon`/`authenticated`.

### Menyiapkan Supabase

1. Buat proyek di region Southeast Asia (Singapore).
2. Di SQL Editor, sebagai `postgres` (ganti password dengan string acak):

```sql
CREATE ROLE qris_app LOGIN PASSWORD 'GANTI-DENGAN-PASSWORD-ACAK';
GRANT qris_app TO postgres;  -- role postgres Supabase bukan superuser
CREATE SCHEMA qris AUTHORIZATION qris_app;
ALTER ROLE qris_app SET search_path = qris;
```

3. Settings > API: pastikan `qris` **tidak** ada di "Exposed schemas".
   Data API Supabase mengekspos skema `public` ke `anon`/`authenticated`,
   sedangkan tabel di sini berisi hash password dan secret perangkat.
4. Ambil connection string **Session pooler** (port 5432, IPv4) dari halaman
   Connect di dashboard. Format user pooler (`qris_app.<project-ref>`)
   harus disalin dari sana, lalu tambahkan `?sslmode=require`.
5. Simpan URL itu di luar repo (mis. berkas `data/database-url.txt` di
   folder data di samping folder repo), jangan pernah di-commit.

```bash
export DATABASE_URL='postgresql://qris_app.<project-ref>:<password>@<host>:5432/postgres?sslmode=require'
python3 server/main.py
```

### Pemeriksaan keamanan

Setelah start pertama (supaya tabel sudah dibuat), jalankan dari folder `server`:

```bash
DATABASE_URL=... python3 -I check_supabase.py
# opsional: SUPABASE_URL=... SUPABASE_ANON_KEY=... (uji Data API), EXPECTED_DB_ROLE, DB_SCHEMA
```

Tiap pemeriksaan dicetak `OK` atau `TEMUAN` (role bukan `qris_app` atau
superuser, `anon`/`authenticated` punya akses ke skema, tabel tanpa RLS,
tabel aplikasi di `public`, atau Data API menjawab 200 untuk
`/rest/v1/invoices`). Kode keluar 0 bila semua aman, 1 bila ada
`TEMUAN`, 4 bila `DATABASE_URL` kosong. Perbaiki setiap `TEMUAN` sebelum
produksi.

### Migrasi dari SQLite

1. Hentikan server (HP menahan notifikasi di antreannya).
2. Salin `app.db` sebagai cadangan, mis. ke `backups/pra-supabase-<tanggal>.db`.
3. Dari folder `server`, dengan `DATABASE_URL` di environment:

```bash
python3 -I migrate_sqlite_to_pg.py --sqlite /jalur/ke/app.db --yes
```

Kode keluar: `0` berhasil dan jumlah baris terverifikasi; `1` galat database
(transaksi dibatalkan; lihat catatan NUL di bawah); `2` tujuan tidak kosong; `3` verifikasi jumlah
baris tidak cocok; `4` argumen salah atau `DATABASE_URL` kosong.

4. Start server dengan `DATABASE_URL` terisi, lalu verifikasi: login ke
   dashboard (`/healthz` tidak menyentuh database, jadi 200 di sana belum
   membuktikan koneksi Postgres), tagihan lama tampil, `devices.last_seen_at`
   bergerak (heartbeat HP maks 3 menit), `check_supabase.py` semua `OK`.
5. Tes Rp100: buat tagihan lalu bayar. Selisih `events.received_at` dan
   `events.posted_at` seharusnya di bawah 1,5 detik, dan status lunas tampil
   di halaman paling lama 3 detik.

**Mundur.** Bila langkah 4 atau 5 gagal dan tidak bisa diperbaiki dalam 30
menit: hentikan server, hapus atau ganti nama `DATABASE_URL` (mis. ubah
berkas `database-url.txt` menjadi `database-url.txt.off`), lalu start lagi.
Server kembali ke `app.db` yang tidak tersentuh selama peralihan.
Agar penggantian nama berkas itu benar-benar mengembalikan SQLite, skrip
start harus memuat `DATABASE_URL` hanya bila berkasnya ada, mis.:

```powershell
$f = 'C:\jalur\ke\data\database-url.txt'
if (Test-Path -LiteralPath $f) { $env:DATABASE_URL = (Get-Content -Raw -LiteralPath $f).Trim() }
```

Pembayaran yang masuk selama mode Postgres hanya ada di Postgres; ambil
daftarnya lalu cocokkan manual di dashboard:

```sql
SELECT id, amount, outcome, invoice_id, received_at
FROM qris.events            -- sesuaikan dengan DB_SCHEMA
WHERE received_at >= <waktu_mulai_peralihan_ms>;
```

Simpan `app.db` dan cadangan pra-migrasi minimal 30 hari.

**Migrasi berhenti dengan kode 1 karena karakter NUL.** Postgres menolak
karakter `\x00` di kolom teks, sedangkan SQLite menyimpannya. Migrasi
dibatalkan seluruhnya (tidak ada data separuh jalan) dan pesan galat
menyebut tabelnya. Pada **salinan** `app.db` (jangan yang dipakai server),
cari barisnya lalu ganti NUL dengan U+FFFD, kemudian ulangi migrasi dengan
salinan itu:

```sql
-- contoh untuk satu kolom; ganti tabel dan kolomnya
SELECT id FROM contact_messages WHERE instr(CAST(message AS BLOB), x'00') > 0;
```

```python
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])  # SALINAN app.db
for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall():
    for _, kol, tipe, *_ in c.execute(f'PRAGMA table_info("{t}")').fetchall():
        if tipe.upper() == "BLOB":
            continue
        for rid, v in c.execute(f'SELECT rowid, "{kol}" FROM "{t}" WHERE typeof("{kol}")=\'text\' '
                                f'AND instr(CAST("{kol}" AS BLOB), x\'00\') > 0').fetchall():
            c.execute(f'UPDATE "{t}" SET "{kol}"=? WHERE rowid=?', (v.replace("\x00", "\ufffd"), rid))
c.commit()
```

Setelah migrasi, NUL yang dikirim klien (HP atau form) ke server Postgres
otomatis diganti U+FFFD saat disimpan, jadi tidak lagi menggagalkan request.

### Backup

Di mode Postgres, backup berkas SQLite (`backup.py`) dimatikan dan
mencetak petunjuk sekali. Pakai `scripts/backup-supabase.ps1` (butuh
`pg_dump`), manual atau dari Task Scheduler:

```powershell
.\scripts\backup-supabase.ps1 -UrlFile ..\data\database-url.txt -Schema qris -OutDir ..\data\backups -Keep 14 -PgDump pg_dump.exe
```

Bawaan: `-UrlFile` = `..\..\data\database-url.txt` relatif terhadap
skrip (folder `data` di samping folder repo), `-Schema qris`,
`-Keep 14`. Backup harian bawaan Supabase bergantung pada paket; periksa
paket Anda dan jangan mengandalkannya saja.

### Catatan produksi

- Set `OPERATOR_EMAIL`. Tanpanya, operator adalah merchant terlama dan
  bila waktu buatnya sama dipilih lewat `id` acak.
- Paket gratis Supabase dapat menjeda proyek yang tidak aktif; periksa
  kebijakan terbarunya sebelum dipakai untuk pembayaran sungguhan.
- **Vercel/serverless tidak didukung.** Server butuh proses yang hidup
  terus: worker latar tiap 2 detik (`webhooks.run_forever`), long-poll
  30 detik, dan state di memori (`_rate_hits`, `_poll_counts` di
  `http_app.py`). Gunakan VPS, server rumah dengan tunnel, atau host Docker.

## Lisensi dan kredit

MIT (lihat `LICENSE`). QRISTrack berbasis proyek open-source
[qris-listener](https://github.com/budimanw1/qris-listener) karya Indra,
yang juga berlisensi MIT.

Beberapa nama teknis lama sengaja dipertahankan supaya aplikasi yang sudah
terpasang dan integrasi yang ada tetap jalan: paket Android
`id.qrislistener.app`, tautan pairing `qrislistener://`, endpoint
`/.well-known/qris-listener.json`, nama kelas SDK `QrisListener`, dan id
gateway WooCommerce `qris_listener`.
