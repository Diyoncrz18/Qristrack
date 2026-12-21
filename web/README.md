# web: server Next.js QRISTrack

Folder ini adalah pengganti bertahap server Python (`server/`) dengan Next.js. Fase 1 memindahkan `/healthz`, respons 405/OPTIONS yang seragam, dan heartbeat listener. Fase 2 memindahkan seluruh jalur pembayaran HP (`/v1/listener/*`). Fase 3 memindahkan API merchant (`/api/v1/*` dan `/api/v2/*`). Alasan dan rencananya ada di [spec migrasi](../docs/superpowers/specs/2026-12-19-migrasi-nextjs-design.md). Kontrak HTTP harus identik dengan server Python, yang tetap menjadi sumber kebenaran.

Skema database dibuat oleh `server/db.py` (`db.init()`), bukan oleh Next.js. Next.js tidak pernah menjalankan DDL. Sejak fase 3 ini termasuk tabel `rate_hits`: jalankan server Python (yang memanggil `db.init()`) terhadap skema itu sebelum Next.js melayani permintaan.

## Persiapan

```powershell
npm --prefix web install
```

## Tes unit

Butuh Postgres uji. `TEST_DATABASE_URL` hanya diisi di sesi terminal, jangan ditulis ke berkas atau di-commit.

```powershell
$env:TEST_DATABASE_URL = "<url cluster uji>"
npm --prefix web test
```

## Build

```powershell
npm --prefix web run build
```

Hasilnya build standalone di `web/.next/standalone/`.

## Suite kontrak terhadap Next.js

Jalankan dari `server/`. Port uji: 8788 (`test_contract_dasar.py`), 8789 (`test_contract_listener.py`), 8790 (`test_contract_bayar.py`), 8798 (`test_api_v2.py`), dan 8800 (`test_contract_api.py`). Jangan memakai 8791 (server produksi) atau 8795 (pratinjau): kedua port itu milik layanan nyata, dan suite menjalankan server uji yang menulis data.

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

`<url cluster uji>` adalah URL Postgres uji lokal. Bila clusternya trust-auth lokal, URL tidak memakai password; jangan pernah menulis URL berpassword ke berkas atau commit. Total pemeriksaan: dasar 13, listener 31, bayar 92, API merchant 85 (`test_contract_api.py`), API v2 40 (`test_api_v2.py`).

Ganti `test_contract_dasar.py` dengan `test_contract_listener.py`, `test_contract_bayar.py`, `test_contract_api.py`, atau `test_api_v2.py` untuk suite lain. Semua suite Next.js sekaligus: `python scripts/run_suites.py --mode nextjs` (dari akar repo, setelah build, dengan `TEST_DATABASE_URL`). Setiap pemeriksaan mencetak `OK <nama>` atau `GAGAL <nama>` dan berhenti di kegagalan pertama. Lolos berarti baris terakhir `Semua N pemeriksaan lolos.` (`test_api_v2.py`: `Semua N pemeriksaan API v2 lolos.`).

## Fase 2: jalur pembayaran HP

Endpoint listener yang sudah pindah: `pair`, `events` (parser DANA ketat), `check`, tagihan listener (`invoices`), dan tandai lunas, termasuk `record_event` dan antrean `webhook_deliveries`. `test_contract_bayar.py` (92 pemeriksaan, port 8790) lolos di Python SQLite, Python Postgres, dan Next.js.

Keputusan fase 2:

1. Notifikasi dan percobaan pertama webhook pindah ke fase 4, bersama pelindung SSRF. Fase 2 hanya mengantrekan `webhook_deliveries` seperti Python.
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

## Vektor kebenaran

Parser DANA, QRIS, dan semantik `int()`/`json` Python dipakai ulang lewat vektor kebenaran `web/lib/vektor-python.json`. Bangun ulang dengan generator di `server/`:

```powershell
cd server
python test_vektor_web.py          # bandingkan dengan berkas, harus lolos
python test_vektor_web.py --tulis  # tulis ulang setelah mengubah kasus atau kode Python yang divektorkan
```
