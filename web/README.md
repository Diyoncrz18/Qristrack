# web: server Next.js QRISTrack

Folder ini adalah pengganti bertahap server Python (`server/`) dengan Next.js. Fase 1 hanya memindahkan `/healthz`, respons 405/OPTIONS yang seragam, dan heartbeat listener. Alasan dan rencananya ada di [spec migrasi](../docs/superpowers/specs/2026-12-19-migrasi-nextjs-design.md). Kontrak HTTP harus identik dengan server Python, yang tetap menjadi sumber kebenaran.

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

Jalankan dari `server/`. Port uji: 8788 (`test_contract_dasar.py`) dan 8789 (`test_contract_listener.py`). Jangan memakai 8791 (server produksi) atau 8795 (pratinjau): kedua port itu milik layanan nyata, dan suite menjalankan server uji yang menulis data.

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

`<url cluster uji>` adalah URL Postgres uji lokal. Bila clusternya trust-auth lokal, URL tidak memakai password; jangan pernah menulis URL berpassword ke berkas atau commit. Total pemeriksaan: dasar 12, listener 31.

Ganti `test_contract_dasar.py` dengan `test_contract_listener.py` untuk suite listener. Setiap pemeriksaan mencetak `OK <nama>` atau `GAGAL <nama>` dan berhenti di kegagalan pertama. Lolos berarti baris terakhir `Semua N pemeriksaan lolos.`
