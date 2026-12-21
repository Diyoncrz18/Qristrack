# web: server Next.js QRISTrack

Folder ini adalah pengganti bertahap server Python (`server/`) dengan Next.js. Fase 1 memindahkan `/healthz`, respons 405/OPTIONS yang seragam, dan heartbeat listener. Fase 2 memindahkan seluruh jalur pembayaran HP (`/v1/listener/*`). Alasan dan rencananya ada di [spec migrasi](../docs/superpowers/specs/2026-12-19-migrasi-nextjs-design.md). Kontrak HTTP harus identik dengan server Python, yang tetap menjadi sumber kebenaran.

Skema database dibuat oleh `server/db.py` (`db.init()`), bukan oleh Next.js. Next.js tidak pernah menjalankan DDL.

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

Jalankan dari `server/`. Port uji: 8788 (`test_contract_dasar.py`), 8789 (`test_contract_listener.py`), dan 8790 (`test_contract_bayar.py`). Jangan memakai 8791 (server produksi) atau 8795 (pratinjau): kedua port itu milik layanan nyata, dan suite menjalankan server uji yang menulis data.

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

`<url cluster uji>` adalah URL Postgres uji lokal. Bila clusternya trust-auth lokal, URL tidak memakai password; jangan pernah menulis URL berpassword ke berkas atau commit. Total pemeriksaan: dasar 13, listener 31, bayar 92.

Ganti `test_contract_dasar.py` dengan `test_contract_listener.py` atau `test_contract_bayar.py` untuk suite lain. Setiap pemeriksaan mencetak `OK <nama>` atau `GAGAL <nama>` dan berhenti di kegagalan pertama. Lolos berarti baris terakhir `Semua N pemeriksaan lolos.`

## Fase 2: jalur pembayaran HP

Endpoint listener yang sudah pindah: `pair`, `events` (parser DANA ketat), `check`, tagihan listener (`invoices`), dan tandai lunas, termasuk `record_event` dan antrean `webhook_deliveries`. `test_contract_bayar.py` (92 pemeriksaan, port 8790) lolos di Python SQLite, Python Postgres, dan Next.js.

Keputusan fase 2:

1. Notifikasi dan percobaan pertama webhook pindah ke fase 4, bersama pelindung SSRF. Fase 2 hanya mengantrekan `webhook_deliveries` seperti Python.
2. Pembatas laju pairing disimpan di memori proses sampai fase 3 memindahkannya ke Postgres.
3. IP klien adalah entri pertama `X-Forwarded-For` bila sah, selain itu `"unknown"`. Header dipercaya apa adanya: aman di Vercel (header ditimpa), bisa dipalsukan pada build standalone tanpa proxy, dan ejaan IPv6 tidak dinormalkan seperti `str(ip_address(...))` Python. Fase 3 menambah aturan proxy tepercaya dan batas gagal pairing yang tidak bergantung IP.

Parser DANA, QRIS, dan semantik `int()`/`json` Python dipakai ulang lewat vektor kebenaran `web/lib/vektor-python.json`. Bangun ulang dengan generator di `server/`:

```powershell
cd server
python test_vektor_web.py          # bandingkan dengan berkas, harus lolos
python test_vektor_web.py --tulis  # tulis ulang setelah mengubah kasus atau kode Python yang divektorkan
```
