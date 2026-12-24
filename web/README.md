# web: server Next.js QRISTrack

Folder ini adalah pengganti bertahap server Python (`server/`) dengan Next.js. Fase 1 memindahkan `/healthz`, respons 405/OPTIONS yang seragam, dan heartbeat listener. Fase 2 memindahkan seluruh jalur pembayaran HP (`/v1/listener/*`). Fase 3 memindahkan API merchant (`/api/v1/*` dan `/api/v2/*`). Fase 4 memindahkan pengiriman webhook, notifikasi chat, dan tugas terjadwal. Alasan dan rencananya ada di [spec migrasi](../docs/superpowers/specs/2026-12-19-migrasi-nextjs-design.md). Kontrak HTTP harus identik dengan server Python, yang tetap menjadi sumber kebenaran.

Skema database dibuat oleh `server/db.py` (`db.init()`), bukan oleh Next.js. Next.js tidak pernah menjalankan DDL. Sejak fase 3 ini termasuk tabel `rate_hits`: jalankan server Python (yang memanggil `db.init()`) terhadap skema itu sebelum Next.js melayani permintaan.

## Persiapan

```powershell
npm --prefix web install
```

## Tes unit

Butuh Postgres uji. `TEST_DATABASE_URL` hanya diisi di sesi terminal, jangan ditulis ke berkas atau di-commit.

**Periksa dulu cluster mana yang menjawab.** Suite kontrak menghapus skema (`DROP SCHEMA`), dan port yang sama bisa dipakai cluster proyek lain. Jalankan tes hanya bila perintah kedua di bawah mencetak folder data cluster uji Anda.

```powershell
$env:TEST_DATABASE_URL = "<url cluster uji>"
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -w -Atc "show data_directory" -d $env:TEST_DATABASE_URL
```

```powershell
npm --prefix web test
```

## Build

```powershell
npm --prefix web run build
```

Hasilnya build standalone di `web/.next/standalone/`.

## Suite kontrak terhadap Next.js

Jalankan dari `server/`. Port uji: 8788 (`test_contract_dasar.py`), 8789 (`test_contract_listener.py`), 8790 (`test_contract_bayar.py`), 8798 (`test_api_v2.py`), 8800 (`test_contract_api.py`), dan 8801 (`test_contract_webhook.py`). Jangan memakai 8791 (server produksi) atau 8795 (pratinjau): kedua port itu milik layanan nyata, dan suite menjalankan server uji yang menulis data.

Suite dengan `TEST_DATABASE_URL` menghapus skema: periksa dulu cluster yang menjawab, lihat peringatan di [Tes unit](#tes-unit).

```powershell
cd server
# server Python, SQLite
python test_contract_dasar.py
# server Python, Postgres
$env:TEST_DATABASE_URL = "<url cluster uji>"; python test_contract_dasar.py
# server Next.js (butuh Postgres dan build standalone)
npm --prefix ..\web run build
$env:QT_SERVER_CMD = "node .next/standalone/server.js"; $env:QT_SERVER_CWD = "../web"; python test_contract_dasar.py
# bersihkan env agar run berikut di sesi yang sama tidak diam-diam menuju Next.js atau Postgres
Remove-Item Env:QT_SERVER_CMD, Env:QT_SERVER_CWD, Env:TEST_DATABASE_URL
```

`<url cluster uji>` adalah URL Postgres uji lokal. Bila clusternya trust-auth lokal, URL tidak memakai password; jangan pernah menulis URL berpassword ke berkas atau commit. Total pemeriksaan: dasar 13, listener 31, bayar 92, API merchant 85 (`test_contract_api.py`), API v2 40 (`test_api_v2.py`), webhook 58 di Python dan 69 di Next.js (`test_contract_webhook.py`; selisihnya pemeriksaan khusus Next.js).

Ganti `test_contract_dasar.py` dengan `test_contract_listener.py`, `test_contract_bayar.py`, `test_contract_api.py`, `test_contract_webhook.py`, atau `test_api_v2.py` untuk suite lain. Semua suite Next.js sekaligus: `python scripts/run_suites.py --mode nextjs` (dari akar repo, setelah build, dengan `TEST_DATABASE_URL`). Setiap pemeriksaan mencetak `OK <nama>` atau `GAGAL <nama>` dan berhenti di kegagalan pertama. Lolos berarti baris terakhir `Semua N pemeriksaan lolos.` (`test_api_v2.py`: `Semua N pemeriksaan API v2 lolos.`).

## Fase 2: jalur pembayaran HP

Endpoint listener yang sudah pindah: `pair`, `events` (parser DANA ketat), `check`, tagihan listener (`invoices`), dan tandai lunas, termasuk `record_event` dan antrean `webhook_deliveries`. `test_contract_bayar.py` (92 pemeriksaan, port 8790) lolos di Python SQLite, Python Postgres, dan Next.js.

Keputusan fase 2:

2. Pembatas laju pairing disimpan di Postgres sejak fase 3 (Keputusan 2 fase 3).
3. Aturan IP klien dan batas gagal pairing tanpa bergantung IP: lihat Keputusan 3 fase 3.

## Fase 3: API merchant v1 dan v2

Yang pindah: v1 (`POST` dan `GET /api/v1/invoices`, `GET /api/v1/invoices/{id}`) dan v2 (buat, daftar, detail, batal, dan simulasi tagihan; `events` dengan long-poll `wait=30`; `qris`; `devices`; `openapi.json`). `/api/docs` dan berkas `/static/` menyusul di fase 5.

Keputusan fase 3 (lengkapnya di [rencana fase 3](../docs/superpowers/plans/2026-12-21-migrasi-nextjs-fase-3.md)):

2. Pembatas laju di tabel Postgres `rate_hits` dengan jendela geser seperti Python. Dua request yang persis bersamaan di batas kuota bisa sama-sama lolos.
3. IP klien diambil dari entri pertama `X-Forwarded-For` hanya bila `VERCEL=1` atau `TRUST_PROXY=1`, lalu dinormalkan seperti `str(ipaddress.ip_address(...))` Python. Selain itu, atau bila nilainya bukan IP sah, semua klien berbagi bucket `"unknown"`; itulah batas gagal pairing yang tidak bergantung IP.
4. Pembuatan tagihan ber-`Idempotency-Key` berjalan dalam satu transaksi yang diawali advisory lock per merchant dan key.
5. Long-poll memakai satu transaksi per putaran (tidur 1 detik). Batas 5 long-poll aktif per merchant dihitung per instans. Route v2 memakai `maxDuration = 60`.

`TRUST_PROXY=1` dipakai untuk build standalone di belakang reverse proxy. Proxy itu wajib **menimpa** `X-Forwarded-For`, bukan menambahkan di belakangnya (di nginx: `proxy_set_header X-Forwarded-For $remote_addr;`, bukan `$proxy_add_x_forwarded_for`). Kalau hanya menambahkan, klien bisa memilih sendiri entri pertama dan lolos dari batas pairing. Vercel sudah menimpa header itu. Port Next.js harus hanya bisa dijangkau lewat proxy itu, karena klien yang tersambung langsung bisa mengisi `X-Forwarded-For` sendiri. Server Python tidak membaca `TRUST_PROXY`: ia memercayai `X-Forwarded-For` hanya dari peer loopback.

Perbedaan yang diterima dibanding server Python:

- Path persis `/api/v1/` dan `/api/v2/` tanpa segmen dijawab 404 bawaan Next.js.
- IPv6 berzona (`fe80::1%eth0`) menjadi `"unknown"`.
- Header yang dikirim ganda digabung Node (`a, b`), sedangkan Python mengambil yang pertama.
- `instance` pada problem kehilangan `?` kosong di ujung path.
- `instance` dan routing v2 memakai URL yang dinormalisasi WHATWG: segmen titik diselesaikan (`/api/v2/x/../invoices` menampilkan daftar, Python menjawab 404), dan karakter seperti `'"<>` di query di-percent-encode di `instance`.
- Karakter NUL di teks tetap 500 di kedua server sampai PR Python temuan fase 2 dicerminkan sebelum fase 6.
- Node memangkas spasi di ujung nilai header (misalnya `X-API-Key`), Python tidak: key benar yang diikuti spasi diterima Next.js tetapi dijawab 401 oleh Python.
- Next.js 16 menyisipkan `x-forwarded-proto: http` bila klien tidak mengirimnya, jadi `baseUrl` memperlakukan `http` seperti header yang tidak ada. `X-Forwarded-Proto: http` eksplisit pada host publik menghasilkan URL bayar `https`, sedangkan Python menghasilkan `http`.

## Fase 4: webhook, notifikasi, dan tugas terjadwal

Yang pindah:

- Percobaan pertama webhook dan notifikasi (Telegram, Discord, Slack), dikirim di `after()` setelah event dicatat.
- `GET /api/internal/cron`: coba ulang webhook, sapuan HP offline, dan retensi. Jadwalnya belum dipasang; lihat "Menjadwalkan cron" di bawah.
- Penjaga SSRF: aturan dan teks alasannya sama dengan Python, kecuali yang dicatat di bawah. Alamat diperiksa di dalam `lookup` koneksi, jadi yang diperiksa sama dengan yang dihubungi. Redirect tidak diikuti.

Tombol tes notifikasi, tes webhook, dan "Kirim ulang" adalah form dasbor dan menyusul di fase 5. Keputusan lengkapnya di [rencana fase 4](../docs/superpowers/plans/2026-12-24-migrasi-nextjs-fase-4.md).

### Berbagi database dengan server Python

Urutannya wajib:

1. Merge fase 4.
2. Pemilik menjalankan ulang server Python live dengan kode hasil merge itu.
3. Baru Next.js boleh diarahkan ke skema `qris`.

Tanpa langkah 2, webhook bisa terkirim dobel: pekerja Python lama mengirim baris tanpa mengklaimnya.

### Pencegahan dobel dan hilang

Pengirim menyewa baris dengan memajukan `next_retry_at` 120 detik, lalu mengirim di luar transaksi.

| Kejadian | Yang terjadi |
|---|---|
| `after()` dan cron, atau dua cron, berebut baris | `FOR UPDATE SKIP LOCKED`: satu menang, yang lain melewati |
| Pekerja Python dan Next.js berebut baris | Next.js menang: `UPDATE` bersyarat Python mengenai 0 baris. Python menang: `next_retry_at` sudah maju, jadi Next.js melewati baris itu |
| `after()` tidak jalan | Baris tetap `pending`; cron mengirimnya |
| Proses mati saat mengirim | Sewa habis, cron mengirim ulang |
| `next_retry_at` diubah saat kiriman berjalan ("Kirim ulang") | Hasil kiriman lama tidak menimpa |
| Transaksi event batal | `after()` tidak menemukan event, tidak mengirim |
| Dua server menyapu HP offline | `UPDATE devices` bersyarat: hanya satu yang mencatat event |

Jaminan webhook adalah minimal sekali. Dobel masih mungkin bila penerima sudah menjawab 200 tetapi hasilnya tidak tercatat (proses mati atau database gagal): baris dikirim lagi setelah sewa 120 detik, dengan `webhook-id` yang sama, jadi penerima bisa mengabaikannya. Python sama. Notifikasi chat dikirim paling banyak sekali oleh server yang mencatat event, tanpa coba ulang.

Selama kedua server berbagi database:

- Jam kedua mesin harus sinkron. Bila selisihnya lebih dari sewa 120 detik, kiriman bisa dobel.
- Kembali ke server Python versi sebelum fase 4 selagi Next.js memakai `qris` memunculkan dobel lagi. Rollback harus memakai kode fase 4, atau Next.js dimatikan dulu.
- Server mana pun bisa mengambil kiriman mana pun, jadi URL yang hanya bisa dijangkau dari PC bisa gagal satu percobaan dari Vercel.

### Env

| Env | Isi |
|---|---|
| `CRON_SECRET` | Acak, minimal 16 karakter (panjangnya tidak diperiksa kode). Bila kosong, cron menjawab 401 untuk semua permintaan. |
| `ALLOW_LOCAL_WEBHOOKS` | `1` mengizinkan URL `localhost`, `127.0.0.1`, dan `::1`. Hanya untuk uji lokal; **jangan pernah diisi di Vercel**. |
| `RETENTION_SEEN_SIGNATURES_DAYS` | Bawaan 30 |
| `RETENTION_IDEMPOTENCY_KEYS_DAYS` | Bawaan 7 |
| `RETENTION_WEBHOOK_DELIVERIES_DAYS` | Bawaan 90; baris `pending` tidak pernah dihapus |
| `RETENTION_EVENTS_DAYS` | Bawaan 180 |
| `RETENTION_API_EVENTS_DAYS` | Bawaan 180 |

Untuk `RETENTION_*`, angka 0 atau negatif mematikan sapuan tabel itu; kosong atau bukan angka memakai bawaan.

### Menjadwalkan cron

Route cron harus dipanggil tiap menit. Tanpa jadwal, Next.js tidak mencoba ulang webhook yang gagal dan tidak menghapus data lama, dan HP yang mati bisa tidak tercatat offline.

**Di Vercel**, jadwalnya dipasang di fase 6 dan butuh paket Pro. Paket Hobby hanya mengizinkan cron sekali sehari, dan jadwal yang lebih sering membuat deploy gagal. Isi `web/vercel.json` yang dibuat saat itu:

```json
{
  "crons": [{ "path": "/api/internal/cron", "schedule": "* * * * *" }]
}
```

Vercel mengirim `CRON_SECRET` dari env proyek sebagai header `Authorization`.

**Di luar Vercel**, jadwalkan perintah ini tiap menit, dengan `CRON_SECRET` yang sama dengan milik server:

```powershell
Invoke-RestMethod -Uri "<url server>/api/internal/cron" -Headers @{ Authorization = "Bearer $env:CRON_SECRET" }
```

Retensi jalan sendiri bila cron dipanggil pada menit 0. Untuk menjalankannya saat itu juga, pakai `<url server>/api/internal/cron?retensi=1`.

### Perbedaan yang diterima dibanding server Python

- Status tagihan di-commit bersama event dan antrean webhooknya. Python meng-commit status lebih dulu. Jawaban HTTP sama.
- Percobaan ulang pertama datang 60 sampai 120 detik setelah gagal (cron per menit), bukan 60 sampai 62 detik.
- Batas 15 detik dihitung total, termasuk DNS dan TLS; Python menghitungnya per operasi soket.
- Nama host (selain loopback) dicari langsung ke server DNS (A dan AAAA), tanpa berkas hosts dan tanpa sufiks pencarian; Python memakai resolver sistem. Dengan resolver sistem di Node (`dns.lookup`), DNS mati milik satu merchant menahan kiriman merchant lain.
- Event yang tercatat selama `GET /api/v2/events?wait=30` baru dikirim setelah respons selesai, atau oleh cron.
- Kiriman satu kelompok (paling banyak 20) berjalan bersamaan, jadi urutan tiba tidak dijamin.
- Batas 20 itu tidak berlaku lintas event: tiap event memulai percobaan pertamanya sendiri. Banyak tagihan yang kedaluwarsa bersamaan bisa membuka banyak koneksi ke satu penerima, sedangkan Python mengirim satu per satu.
- Bila klien putus sebelum COMMIT, percobaan pertama menunggu commit sampai sekitar 4,5 detik. Bila commit lebih lambat dari itu, webhook dikirim cron dan notifikasi chat hilang.
- Teks `error` untuk kegagalan jaringan memakai pesan Node. Kata kunci `timed out`, `certificate`, dan `ssl` tetap ada.
- URL dinormalkan WHATWG: `https://127.1/` ditolak sebagai loopback, Python menolaknya dengan alasan lain. URL yang tidak terbaca ditolak dengan `URL tidak valid`; Python menjawab `skema tidak didukung` atau melempar galat.
- URL webhook ber-`user:pass@` dikirim dengan Basic auth; di Python URL seperti itu selalu gagal.
- Notifikasi membawa `User-Agent: QRISTrack-Webhooks/1`. Python memakai bawaan urllib, yang ditolak Discord dengan 403.
- Sapuan HP offline memproses merchant satu per satu tanpa batas waktu sendiri. Sekarang aman; dengan ribuan merchant akan mendekati `maxDuration` 60 detik.

## Vektor kebenaran

Parser DANA, QRIS, dan semantik `int()`/`json` Python dipakai ulang lewat vektor kebenaran `web/lib/vektor-python.json`. Bangun ulang dengan generator di `server/`:

```powershell
cd server
python test_vektor_web.py          # bandingkan dengan berkas, harus lolos
python test_vektor_web.py --tulis  # tulis ulang setelah mengubah kasus atau kode Python yang divektorkan
```
