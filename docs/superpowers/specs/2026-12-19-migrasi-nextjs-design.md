# Desain Migrasi Server QRISTrack ke Next.js + Supabase

Tanggal: 2026-12-19. Status: usulan, menunggu tinjauan pemilik.

## Tujuan

Server QRISTrack (`server/`, Python stdlib, sekitar 8.700 baris di luar tes)
ditulis ulang menjadi aplikasi Next.js yang bisa di-deploy di Vercel, dengan
database tetap di Supabase Postgres. Setelah peralihan, tidak ada lagi proses
server yang harus dijaga tetap hidup di PC atau VPS.

## Bukan tujuan

- Mengubah perilaku, alur, atau tampilan. Ini pemindahan, bukan fitur baru.
- Mengubah aplikasi Android, SDK (PHP, WordPress, Node), server MCP, atau isi
  situs docs.
- Memakai Supabase Auth atau Supabase Data API (PostgREST). Skema `qris`
  memang tidak dibuka ke Data API.
- Realtime Supabase untuk halaman bayar. Dicatat sebagai fase opsional
  setelah peralihan.

## Keputusan (bisa dibatalkan pemilik sebelum fase 1 dimulai)

1. **Kontrak HTTP identik.** Path, metode, kode status, header yang dibaca
   klien, nama field JSON, dan kode galat (`{"code", "message"}`) sama persis
   dengan server Python. Byte JSON boleh beda (spasi, escape non-ASCII); isi
   setelah di-parse harus sama. Akibatnya APK, SDK, MCP, dan docs tidak
   berubah sama sekali.
2. **Skema Postgres yang sama dipakai bersama.** Next.js membaca dan menulis
   tabel yang sudah ada di skema `qris` (`server/schema_pg.sql`). Tidak ada
   migrasi data. Pemilik DDL tetap `server/db.py` sampai fase 7; Next.js
   tidak pernah menjalankan DDL.
3. **Berbagi skema butuh klaim di kedua server.** Sejak fase 4 pekerja
   webhook Python mengklaim baris sebelum mengirim. Next.js baru boleh memakai
   skema produksi setelah server Python live dijalankan ulang dengan kode itu;
   sebelum itu webhook bisa dobel. Pengembangan memakai skema uji
   `test_<suite>`.
4. **Rollback = kembalikan DNS.** Karena database sama, peralihan balik cukup
   dengan menyalakan server Python lagi dan mengarahkan domain kembali.
5. **Autentikasi buatan sendiri dipertahankan.** Tabel `sessions`, hash
   `pbkdf2_sha256$<iterasi>$<salt b64>$<digest b64>` (`server/security.py:23`),
   API key (hash, prefix, last4, kunci lama dengan masa tenggang), dan HMAC
   perangkat (`X-KQ-Device`, `X-KQ-Timestamp`, `X-KQ-Signature`, string kanonik
   `ts\nMETHOD\npath\nbody`, jendela 300 detik, anti-replay lewat
   `seen_signatures`). Akun lama tetap bisa masuk tanpa reset.
6. **Pagar kontrak = tes Python yang sudah ada.** Suite black-box (`test_e2e`,
   `test_api_v2`, `test_superior`) bisa menyalakan server lain lewat env
   `QT_SERVER_CMD`, di mode Postgres (`TEST_DATABASE_URL`). Suite yang sama
   harus lolos di server Python dan di Next.js. Pemeriksaan HTML dibuat tidak
   peka jenis kutip (React menulis `class="..."`, Python `class='...'`).
7. **Routing lewat route handler catch-all.** `app/v1/listener/[...path]`,
   `app/api/v1/[...path]`, `app/api/v2/[...path]` memakai router kecil sendiri
   supaya 404, 405, dan bentuk galat sama dengan Python. Tidak memakai
   middleware Next.js.
8. **Body mentah dibaca sekali** sebagai byte (`arrayBuffer`) sebelum JSON
   di-parse, karena HMAC perangkat dihitung atas byte body persis. Body
   listener didekode UTF-8 fatal di dalam `authDevice` dengan `ignoreBOM`
   (BOM dipertahankan seperti Python), setelah cek jendela waktu. Request
   listener di-commit dalam empat transaksi seperti Python: auth
   (`seen_signatures`), `last_seen_at`, penyegaran status HP (urut `id`),
   lalu cabang rute.
9. **Pekerjaan latar.** Percobaan pertama webhook dan notifikasi (Telegram,
   Discord, Slack) dikirim di `after()` Next.js begitu event tercatat.
   Retry (jeda pertama 60 detik, `RETRY_DELAYS` di `server/webhooks.py:28`),
   sapuan HP offline, dan pembersihan data berjalan di satu route
   `/api/internal/cron` yang dipanggil Vercel Cron tiap menit dengan
   `CRON_SECRET` (jadwalnya dipasang di fase 6). Pengambilan baris webhook memakai
   `FOR UPDATE SKIP LOCKED` hanya saat memilih, lalu menyewa baris dengan
   memajukan `next_retry_at` 120 detik dan commit; tidak ada kunci yang
   ditahan selama pengiriman. Jadi `after()` dan cron tidak berebut baris.
10. **State di memori dipindah ke Postgres.** Pembatas laju (`_rate_hits`) dan
    percobaan login (`_login_attempts`) di `server/http_app.py` hidup di memori
    proses; di serverless itu tidak bekerja. Diganti tabel baru yang
    ditambahkan lewat `server/db.py` (aditif, aman untuk kedua server).
11. **Backup lokal dihapus.** `server/backup.py` menulis berkas ke disk; di
    Vercel disk tidak permanen. Backup mengandalkan fitur Supabase sesuai
    paket.
12. **Driver Postgres:** paket `postgres` (porsager) lewat pooler transaksi
    Supabase (port 6543) dengan `prepare: false`. Kolom `BIGINT` (semua
    stempel waktu milidetik dan nominal) di-parse menjadi `number`, bukan
    string, supaya JSON tetap berisi angka. Pooler transaksi tidak menyimpan
    `SET search_path` sesi (cara Python, `server/db.py:350`), jadi setiap
    request berjalan dalam satu transaksi yang diawali
    `SET LOCAL search_path TO <DB_SCHEMA>`. Validasi nama skema sama dengan
    Python (`server/db.py:27-31`).
13. **Tampilan:** string `CSS` di `server/templates.py` dipindah apa adanya ke
    `app/globals.css`; markup halaman ditulis ulang sebagai komponen React
    dengan kelas yang sama. Situs docs disalin ke `public/panduan/`.
14. **Letak kode:** folder baru `web/` di repo yang sama. `server/` tetap ada
    sampai fase 7.
15. **Alat:** Next.js versi stabil terbaru saat fase 1 dimulai (App Router),
    TypeScript, npm (pnpm tidak terpasang), Node 24 (sudah terpasang), Vitest
    untuk tes unit.

## Peta fase

Setiap fase berakhir dengan suite kontrak yang lolos di kedua server dan
bisa di-merge sendiri. Fase 1 sampai 4 sudah punya rencana rinci di `docs/superpowers/plans/`.

| Fase | Isi | Pagar selesai |
|---|---|---|
| 1 | Fondasi: sakelar `QT_SERVER_CMD`, kerangka `web/`, modul DB, galat, `/healthz`, metode 405/OPTIONS, autentikasi HMAC perangkat, heartbeat HP | `test_contract_dasar.py` dan `test_contract_listener.py` lolos di kedua server |
| 2 | Jalur pembayaran HP: pair, events (parser DANA ketat `server/amount_parser.py`, pencocokan tagihan, tandai lunas), check, tagihan listener, `record_event` dan antre webhook | `test_contract_bayar.py` lolos di Python SQLite, Python Postgres, dan Next.js |
| 3 | API merchant v1 dan v2: API key dan scope, idempotency, pembatas laju di tabel Postgres `rate_hits`, IP klien tepercaya, tagihan (buat, daftar, detail, batal, simulasi), events long-poll `wait=30`, qris, devices, `openapi.json` | `test_contract_api.py` dan `test_api_v2.py` lolos di Python SQLite, Python Postgres, dan Next.js |
| 4 | Route cron: retry webhook dengan klaim, sapuan HP offline, retensi; pelindung SSRF webhook; percobaan pertama webhook dan notifikasi di `after()` (dikirim bersama pelindung SSRF) | `test_contract_webhook.py` lolos di Python SQLite, Python Postgres, dan Next.js |
| 5 | Halaman: masuk, daftar, keluar, CSRF, dasbor (tagihan, QRIS, perangkat, event, pengaturan, webhook, link, parser, analitik, kontak; termasuk tombol tes notifikasi, tes webhook, dan "Kirim ulang"), `/pay/`, `/l/`, `/panduan/`, `/.well-known/qris-listener.json`, `robots.txt`, header keamanan, `/api/docs`, dan berkas `/static/` (keduanya halaman dan aset statis, jadi ikut fase halaman) | `test_e2e` dan `test_superior` lolos penuh |
| 6 | Peralihan: proyek Vercel, env produksi, jadwal cron tiap menit di `web/vercel.json` (butuh paket Pro, isinya di `web/README.md`), uji di URL pratinjau, matikan server Python, alihkan DNS, pantau 7 hari | pembayaran nyata Rp101 tercatat lunas lewat Vercel |
| 7 | Bersih-bersih: DDL dipindah ke `web/db/`, `server/` dihapus, tes kontrak dipindah | suite kontrak jalan tanpa `server/` |

## Yang menjadi tanggung jawab pemilik

- Akun Vercel paket Pro. Paket Hobby hanya untuk pemakaian pribadi
  non-komersial, sedangkan QRISTrack memverifikasi pembayaran usaha.
- Proyek Supabase produksi, role `qris_app`, dan `DATABASE_URL` (masih
  tertunda dari rencana porting Supabase).
- Domain resmi dan pengaturan DNS-nya.
- Mematikan server Python live (port 8791) saat peralihan.

## Risiko utama

- **Tanda tangan HMAC berubah karena body atau path diubah framework.**
  Dicegah keputusan 7 dan 8, serta `skipTrailingSlashRedirect: true`.
- **Pencocokan nominal salah.** Parser DANA mencegah uang keluar terbaca
  sebagai pembayaran masuk. Dipindah baris per baris beserta seluruh kasus
  ujinya di fase 2.
- **Kiriman webhook dobel atau hilang** saat `after()` dan cron bersinggungan.
  Dicegah klaim `SKIP LOCKED` dan diuji di fase 4.
- **IP klien.** Python hanya memercayai `X-Forwarded-For` dari loopback; di
  Vercel IP diambil dari header yang dipasang Vercel. Pembatas laju per IP
  bergantung pada ini.
- **Biaya fungsi.** Halaman bayar memeriksa status tiap 1 detik dan long-poll
  menahan fungsi sampai 30 detik. Dipantau di fase 6; fase opsional Realtime
  mengurangi beban ini.

## Kriteria selesai migrasi

- Semua suite kontrak lolos di Next.js dalam mode Postgres.
- APK yang terpasang di HP (tanpa dibangun ulang) bisa pair, heartbeat, dan
  mengirim event pembayaran ke Vercel.
- SDK Node dan PHP, server MCP, dan contoh `curl` di docs bekerja tanpa
  perubahan.
- Server Python sudah mati minimal 7 hari tanpa insiden sebelum fase 7.
