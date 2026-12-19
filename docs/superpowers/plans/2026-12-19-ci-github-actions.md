# CI GitHub Actions: Pengujian Ketat dan Keamanan Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Setiap push ke `main` dan setiap PR menjalankan semua suite tes (server Python mode SQLite dan Postgres, Next.js, suite kontrak, SDK, MCP, Android, docs) beserta gerbang cakupan kode dan pemeriksaan keamanan. Merge hanya bisa terjadi bila semuanya hijau.

**Architecture:** Ada satu skrip pelari `scripts/run_suites.py`. Skrip ini dipakai CI dan juga bisa dijalankan developer di laptop, jadi perintah di CI dan di laptop sama. Workflow dibagi tiga:
- `ci.yml`: tes, lint, cakupan, dan build.
- `codeql.yml`: analisis kode statis (SAST).
- `security.yml`: audit dependensi, rahasia, container, dan DAST terjadwal.

Masing-masing berakhir di satu job agregat, sehingga aturan cabang cukup mewajibkan beberapa nama check. Kalau ada yang gagal, CI merah: tidak ada `continue-on-error`, retry, atau `|| true`.

**Tech Stack:** GitHub Actions (runner `ubuntu-latest`), Python 3.12, Postgres 17 (service container), Node 24, PHP 8.3, JDK 17 dan Gradle 8.9, coverage.py, Vitest dengan `@vitest/coverage-v8`, ruff, CodeQL, pip-audit, npm audit, dependency-review-action, gitleaks, Trivy, hadolint, actionlint, zizmor, OWASP ZAP baseline.

**Spec:** Tidak ada dokumen spec terpisah. Permintaan pemilik (2026-12-19): CI/CD di GitHub untuk testing otomatis yang ketat, sehingga setiap fitur dan fungsi dipastikan berjalan, dan keamanan tetap terjaga. Keputusan yang menerjemahkan permintaan itu ada di bagian Keputusan di bawah.

## Keputusan

1. **Satu pelari untuk semua suite.** Suite memakai gaya `check()` dan mencetak `Semua N ... lolos.`. Pelari menilai lolos hanya bila kode keluar 0 **dan** baris terakhir yang tidak kosong diawali `Semua ` dan diakhiri `lolos.`. Dengan begitu suite yang diam-diam berhenti tetap terdeteksi.
2. **Tiga mode backend.**
   - `sqlite` dan `postgres` menjalankan server Python.
   - `nextjs` menjalankan suite kontrak terhadap `web/` lewat `QT_SERVER_CMD` / `QT_SERVER_CWD`.
   - Postgres memakai service container `postgres:17` yang dipakai bersama satu job.
3. **Gerbang cakupan.**
   - Server Python diukur dengan coverage.py lewat hook startup subproses (`COVERAGE_PROCESS_START` dan berkas `.pth`), mencakup cabang (branch).
   - Ambang total memakai angka terukur yang dibulatkan ke bawah, dan tidak boleh diturunkan.
   - Modul kritis wajib minimal 90% per berkas: `security.py`, `amount_parser.py`, `qris.py`, `webhooks.py`.
   - `web/lib` memakai Vitest coverage-v8. Modul murni wajib 100% per berkas: `http.ts`, `errors.ts`, `device-auth.ts`, `services/time.ts`. Sisanya minimal 90% secara global.
   - Pengukuran coverage server hanya sah di Linux. Di Windows, `proc.terminate()` tidak mengirim SIGTERM, jadi data coverage hilang.
4. **Lint dan static analysis.**
   - ruff dengan aturan `E9`, `F`, `B`, `S`. Kode produksi tidak memakai ignore global. Setiap temuan diperbaiki atau diberi `# noqa: <kode>` beserta alasannya di baris yang sama.
   - TypeScript `tsc --noEmit` dengan `strict` yang sudah aktif.
   - Android lint dengan baseline: temuan lama dicatat di baseline, temuan baru membuat CI gagal.
   - hadolint untuk `Dockerfile`, actionlint dan zizmor untuk workflow.
5. **Keamanan.**
   - SAST: CodeQL untuk `python`, `javascript-typescript`, `java-kotlin`, dan `actions`.
   - Dependensi: pip-audit, `npm audit --audit-level=moderate`, dan dependency-review-action pada PR (gagal mulai severity `moderate`).
   - Rahasia: gitleaks atas seluruh riwayat.
   - Container: Trivy atas image Docker (gagal pada `CRITICAL,HIGH` yang sudah ada perbaikannya).
   - DAST: ZAP baseline terjadwal mingguan terhadap container server.
   - Pembaruan: Dependabot untuk `pip`, `npm`, `gradle`, `github-actions`, dan `docker`.
6. **Pengerasan workflow.**
   - Izin bawaan `permissions: contents: read`. Job hanya menaikkan izin yang benar-benar ia perlukan.
   - Setiap `uses:` dipatok ke SHA commit 40 karakter.
   - `persist-credentials: false`.
   - Tidak ada `pull_request_target`, dan nilai `github.event.*` tidak diselipkan langsung ke `run:`.
   - CI tidak butuh secret repositori apa pun, supaya PR dari fork berjalan aman.
7. **Aturan tulisan pemilik.** Baris yang ditambahkan di PR tidak boleh berisi tanda pisah panjang (U+2014). Baris lama tidak diperiksa.
8. **Tes merah lama harus hijau.** Dua tes saat ini merah:
   - `test_parity.py` "SDK Node bekerja": jalur `require()` dengan backslash Windows rusak di string JS.
   - `mcp/test_mcp.py` "api key mode uji dibuat".
   Keduanya diperbaiki sebelum CI menjadi gerbang. CI tidak punya daftar kegagalan yang diizinkan.
9. **Bukan sasaran.**
   - CD/deploy: Vercel dan Supabase baru ada di fase 6 migrasi.
   - Mutation testing: suite black-box berbasis subproses terlalu lambat untuk dijalankan per mutan.
   - Tes instrumentasi Android: butuh emulator.
   - Folder `poc/`: purwarupa lama yang tidak dikirim ke pengguna.
   - ESLint di `web/`: `tsc` strict sudah menjadi gerbang tipe.

## Global Constraints

- Tidak ada tanda pisah panjang (U+2014) di kode, komentar, YAML, dokumen, atau pesan commit. Pesan commit tanpa baris atribusi atau Co-Authored-By.
- Setiap `uses:` di workflow memakai SHA commit penuh, diikuti komentar versi, misalnya `# v4.2.2`.
- Workflow tingkat atas: `permissions: contents: read`. Izin lain dideklarasikan di job yang memakainya.
- Setiap `actions/checkout` memakai `persist-credentials: false`.
- Dilarang memakai `pull_request_target`, `secrets.*` di `ci.yml`, `continue-on-error: true`, dan `|| true` pada langkah uji.
- Setiap job punya `timeout-minutes`: paling lama 30, kecuali `android` 45.
- Versi runtime: Python `3.12`, Node `24`, PHP `8.3`, JDK `17` (Temurin), Gradle `8.9`, image service `postgres:17`.
- Alat dev Python dipatok persis (`==`) di `requirements-dev.txt` di root. `server/requirements.txt` tidak berubah.
- Rahasia uji di CI hanya `TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/qris_test`. Ini kredensial service container sekali pakai di runner, bukan rahasia.
- Server live (port 8791), `C:\MY FOLDER\QRIS-TRACKING\data`, dan port pratinjau 8795 tidak pernah disentuh.
- Perintah uji harus tetap bisa dijalankan di Windows: pakai `sys.executable` dan `pathlib`, jangan jalur bergaya POSIX yang ditulis langsung di kode.
- Push, PR, dan merge di repo publik hanya dengan persetujuan pemilik untuk setiap tindakan.

## Review Focus

1. **Suite gagal tapi keluar dengan kode 0** (misalnya `python -O` melewati `assert`, atau suite menelan exception). CI harus merah. Diuji di Task 1: `verdict(0, "OK a\nGAGAL b\n")` dinilai gagal.
2. **Server sisa dari run sebelumnya masih memegang port uji** sehingga suite menguji server lama. Pelari harus menolak menjalankan suite. Diuji di Task 1: `ports_busy()` mendeteksi soket yang sedang listen.
3. **Mode Postgres dijalankan tanpa `TEST_DATABASE_URL`** lalu diam-diam jatuh ke SQLite. Pelari harus keluar dengan kode 2 tanpa mencetak URL apa pun. Diuji di Task 1.
4. **Coverage subproses tidak terkumpul**, sehingga laporan "No data" terbaca sebagai 0% atau malah dilewati. CI harus merah. Diuji di Task 4: `scripts/coverage_gate.py` gagal bila tidak ada berkas data.
5. **PR dari fork atau isi judul PR dipakai untuk injeksi perintah.** Workflow tidak boleh mengeksekusi teks event. Diuji di Task 7: zizmor bersih dan `scripts/check_workflows.py` menolak pola terlarang.

---

### Task 1: Pelari suite `scripts/run_suites.py`

**Files:**
- Create: `scripts/run_suites.py`, `scripts/test_run_suites.py`

**Interfaces:**
- Produces:
  - `SUITES: dict[str, list[str]]`, berisi jalur relatif terhadap root repo:
    - `sqlite`: `server/test_testdb_switch.py`, `server/test_contract_dasar.py`, `server/test_contract_listener.py`, `server/test_e2e.py`, `server/test_api_v2.py`, `server/test_superior.py`, `server/test_db_compat.py`, `server/test_parity.py`, `mcp/test_mcp.py`
    - `postgres`: `server/test_contract_dasar.py`, `server/test_contract_listener.py`, `server/test_e2e.py`, `server/test_api_v2.py`, `server/test_superior.py`, `server/test_db_compat.py`, `server/test_parity.py`
    - `nextjs`: `server/test_contract_dasar.py`, `server/test_contract_listener.py`
  - `TEST_PORTS = (8788, 8789, 8792, 8793, 8796, 8797, 8798, 8799)`, yaitu port yang dipakai suite saat ini. 8791 (live) dan 8795 (pratinjau) sengaja tidak masuk, supaya server pratinjau yang sedang jalan tidak memblokir tes lokal.
  - `verdict(returncode: int, output: str) -> tuple[bool, str]`: lolos hanya bila `returncode == 0` dan baris terakhir yang tidak kosong diawali `"Semua "` dan diakhiri `"lolos."`. Alasan gagal berbahasa Indonesia, misalnya `"kode keluar 1"` atau `"tanpa baris Semua ... lolos."`.
  - `ports_busy(ports: Iterable[int]) -> list[int]`: port di 127.0.0.1 yang menerima koneksi (`connect_ex`, timeout 0,5 detik).
  - `main(argv: list[str]) -> int`: CLI `--mode {sqlite,postgres,nextjs}` dan `--only NAMA` (boleh berulang, dicocokkan dengan nama berkas).
    - Kode keluar: 0 bila semua lolos, 1 bila ada yang gagal, 2 bila salah pakai.
    - `postgres` dan `nextjs` tanpa `TEST_DATABASE_URL` keluar dengan kode 2 dan pesan yang menyebut nama variabelnya saja.
    - Mode `nextjs` memasang `QT_SERVER_CMD="node .next/standalone/server.js"` dan `QT_SERVER_CWD="../web"`. Mode `sqlite` menghapus `TEST_DATABASE_URL`, `QT_SERVER_CMD`, dan `QT_SERVER_CWD` dari env anak.
    - Setiap suite dijalankan dengan `[sys.executable, <berkas>]`, cwd di folder berkas itu, dan timeout 900 detik. Keluarannya diteruskan langsung ke stdout.
    - Sebelum tiap suite, bila `ports_busy(TEST_PORTS)` tidak kosong, suite itu dinilai gagal dengan alasan `"port terpakai: [...]"` tanpa dijalankan.
    - Semua suite dijalankan sampai habis, lalu dicetak tabel ringkasan `suite | hasil | alasan`.

- [ ] **Step 1: Tulis tes yang gagal** `scripts/test_run_suites.py` dengan gaya `check()` yang sama dengan `server/`:

```python
check("lolos normal", verdict(0, "OK a\n\nSemua 3 pemeriksaan lolos.\n") == (True, ""))
check("paritas lolos", verdict(0, "Semua 9 pemeriksaan paritas lolos.\n")[0])
check("kode 0 tanpa Semua gagal", verdict(0, "OK a\nGAGAL b\n")[0] is False)
check("kode 1 gagal", verdict(1, "Semua 3 pemeriksaan lolos.\n") == (False, "kode keluar 1"))
# soket listen di port bebas terdeteksi; port tertutup tidak
check("port sibuk terdeteksi", ports_busy([busy]) == [busy] and ports_busy([free]) == [])
check("mode nextjs hanya kontrak", [p.split("/")[-1] for p in SUITES["nextjs"]]
      == ["test_contract_dasar.py", "test_contract_listener.py"])
# main(["--mode", "postgres"]) tanpa TEST_DATABASE_URL di env
check("postgres tanpa URL kode 2", rc == 2)
check("mode tak dikenal kode 2", main(["--mode", "mysql"]) == 2)
```

- [ ] **Step 2: Jalankan, pastikan gagal.** Run: `python scripts/test_run_suites.py`. Expected: `ModuleNotFoundError` atau `ImportError`.
- [ ] **Step 3: Implementasikan `scripts/run_suites.py`.**
- [ ] **Step 4: Jalankan, pastikan lolos.** Run: `python scripts/test_run_suites.py`. Expected: `Semua 8 pemeriksaan lolos.`
- [ ] **Step 5: Coba nyata.** Run: `python scripts/run_suites.py --mode sqlite --only test_contract_dasar.py`. Expected: kode keluar 0 dan tabel ringkasan berisi satu baris `lolos`.
- [ ] **Step 6: Commit.** `git commit -m "test(ci): pelari suite tunggal untuk CI dan lokal"`

### Task 2: Hijaukan tes yang merah dan tambah smoke test SDK PHP

**Files:**
- Modify: `server/test_parity.py:259-273`, `mcp/test_mcp.py` (sesuai hasil diagnosis), dan kode server hanya bila diagnosis menunjukkan bug server

**Interfaces:**
- Consumes: `scripts/run_suites.py` (Task 1).

- [ ] **Step 1: Perbaiki jalur SDK Node.** Di `test_parity.py`, sisipkan jalur `require()` ke skrip JS dengan `json.dumps(str(path))`, bukan string dengan kutip tunggal. Jalankan di Windows: `python server/test_parity.py`. Expected: `OK  SDK Node bekerja`.
- [ ] **Step 2: Tambah pemeriksaan `"SDK PHP bekerja"`** tepat setelah pemeriksaan SDK Node.
  - Jalankan `php -r` yang me-`require` `sdk/php/QrisListener.php` (jalur juga lewat `json.dumps`), membuat invoice `amount 3000`, `referenceId "SDK-PHP-1"` dengan key uji, lalu mencetak `SDK PHP invoice <id>`.
  - Lolos bila kode keluar 0 dan keluaran berisi `SDK PHP invoice`.
  - Jika `shutil.which("php")` kosong, pemeriksaan itu GAGAL dengan pesan `php tidak ditemukan`. Pemeriksaan ini tidak boleh dilewati diam-diam.
  - Sesuaikan nama metode dengan API publik di `QrisListener.php`.
- [ ] **Step 3: Diagnosis `mcp/test_mcp.py`.** Jalankan `python mcp/test_mcp.py`, lalu baca HTML respons `POST /settings/api-keys`.
  - Bila halaman berubah sejak redesain dasbor (key tidak lagi tampil di respons POST), perbaiki tesnya supaya mengambil key dari tempat yang sekarang dipakai halaman.
  - Bila server memang tidak membuat key mode uji, perbaiki server dan tambahkan pemeriksaan di `test_e2e.py`.
  - Catat penyebabnya di pesan commit.
  - Perbaiki juga pembersihan di akhir suite: saat ini `os.remove(DB_FILE)` dipanggil sebelum proses server berhenti. Di Windows ini menghasilkan `PermissionError` yang menutupi kegagalan aslinya. Hentikan dan tunggu proses server dulu, baru hapus berkasnya.
- [ ] **Step 4: Jalankan semua lewat pelari.** Run: `python scripts/run_suites.py --mode sqlite`. Expected: kode keluar 0, sembilan baris `lolos`, termasuk `test_parity.py` dan `test_mcp.py`. Dengan `TEST_DATABASE_URL` ke cluster uji lokal (port 5433), jalankan juga `--mode postgres`. Expected: kode keluar 0.
- [ ] **Step 5: Commit.** `git commit -m "test: hijaukan paritas SDK dan MCP, tambah smoke test SDK PHP"`

### Task 3: Lint Python dan penjaga aturan tulisan

**Files:**
- Create: `ruff.toml`, `requirements-dev.txt`, `scripts/check_em_dash.py`, `scripts/test_check_em_dash.py`
- Modify: berkas Python yang memicu temuan

**Interfaces:**
- Produces:
  - `requirements-dev.txt` berisi versi stabil terbaru yang dipatok persis untuk `ruff`, `coverage`, `pip-audit`, `zizmor`.
  - `added_em_dash_lines(diff_text: str) -> list[tuple[str, int, str]]`: memindai keluaran `git diff -U0` dan mengembalikan `(berkas, nomor_baris_baru, isi)` untuk baris `+` (bukan `+++`) yang berisi U+2014.
  - CLI `python scripts/check_em_dash.py <base-ref>`: menjalankan `git diff -U0 <base-ref>...HEAD`, mencetak setiap temuan sebagai `berkas:baris`, lalu keluar dengan kode 1 bila ada temuan dan 0 bila tidak.

- [ ] **Step 1: Tulis tes yang gagal** `scripts/test_check_em_dash.py`. Bangun string U+2014 dengan `chr(0x2014)` supaya berkas tes sendiri bersih:

```python
d = "diff --git a/x.py b/x.py\n+++ b/x.py\n@@ -1,0 +5,2 @@\n+ok\n+a" + chr(0x2014) + "b\n"
check("satu temuan", added_em_dash_lines(d) == [("x.py", 6, "a" + chr(0x2014) + "b")])
check("baris dihapus diabaikan", added_em_dash_lines("+++ b/y\n@@ -3 +3,0 @@\n-" + chr(0x2014) + "\n") == [])
check("bersih", added_em_dash_lines("+++ b/z\n@@ -0,0 +1 @@\n+halo\n") == [])
```

- [ ] **Step 2: Jalankan, pastikan gagal.** Lalu implementasikan, lalu jalankan lagi. Expected: `Semua 3 pemeriksaan lolos.`
- [ ] **Step 3: Tulis `ruff.toml`.**
  - `target-version = "py312"`, `select = ["E9", "F", "B", "S"]`.
  - `per-file-ignores`: `"**/test_*.py" = ["S101", "S105", "S106", "S108", "S310", "S603", "S607"]`, `"scripts/*.py" = ["S603", "S607"]`.
  - `exclude = ["poc", "web", "android"]`.
- [ ] **Step 4: Bersihkan temuan.** Run: `ruff check .`. Setiap temuan di kode produksi diperbaiki, atau diberi `# noqa: Sxxx` dengan alasan singkat di baris yang sama (misalnya `# noqa: S608 nama skema sudah divalidasi`). Jalankan ulang sampai `All checks passed!`, lalu jalankan `python scripts/run_suites.py --mode sqlite` untuk memastikan perbaikan tidak merusak apa pun.
- [ ] **Step 5: Commit.** `git commit -m "chore(ci): ruff, alat dev terpatok, dan penjaga tanda pisah panjang"`

### Task 4: Gerbang cakupan kode server Python

**Files:**
- Create: `server/.coveragerc`, `scripts/coverage_hook.py`, `scripts/coverage_gate.py`, `scripts/test_coverage_gate.py`
- Modify: tambah pemeriksaan di suite yang ada atau berkas tes unit baru `server/test_unit_*.py` untuk modul kritis yang di bawah ambang (didaftarkan juga di `SUITES["sqlite"]` Task 1)

**Interfaces:**
- Consumes: `run_suites.py` (Task 1).
- Produces:
  - `server/.coveragerc`:
    - `[run]`: `branch = True`, `parallel = True`, `sigterm = True`, `source = .`, `omit = test_*.py, testdb.py`, dan `data_file` absolut lewat env `COVERAGE_FILE`.
    - `[report]`: `show_missing = True`, `fail_under = <ambang total>`.
  - `scripts/coverage_hook.py install`: menulis `coverage_startup.pth` (isi: `import coverage; coverage.process_startup()`) ke `site.getsitepackages()[0]`, lalu mencetak lokasinya.
  - `scripts/coverage_gate.py <data-dir>`:
    - Menggabungkan semua `.coverage.*`.
    - Gagal dengan kode 1 bila jumlah berkas data 0.
    - Menjalankan laporan total dengan `fail_under` dari `.coveragerc`.
    - Menjalankan laporan per berkas untuk `CRITICAL = {"security.py": 90, "amount_parser.py": 90, "qris.py": 90, "webhooks.py": 90}`.
    - Mencetak tabel dan keluar dengan kode 1 bila ada yang di bawah ambang.
    - CLI lewat `main(argv: list[str]) -> int`.
    - Fungsi murni yang diuji: `below_threshold(percent_by_file: dict[str, float], thresholds: dict[str, int]) -> list[str]`.

- [ ] **Step 1: Tulis tes yang gagal** `scripts/test_coverage_gate.py`:

```python
check("di atas ambang lolos", below_threshold({"security.py": 93.4}, {"security.py": 90}) == [])
check("di bawah ambang gagal", below_threshold({"qris.py": 71.0}, {"qris.py": 90}) == ["qris.py 71.0% < 90%"])
check("berkas hilang gagal", below_threshold({}, {"webhooks.py": 90}) == ["webhooks.py tidak terukur"])
check("folder data kosong gagal", main([str(folder_kosong)]) == 1)
```

- [ ] **Step 2: Implementasikan ketiga skrip.** Jalankan tesnya. Expected: `Semua 4 pemeriksaan lolos.`
- [ ] **Step 3: Ukur di Linux.** Coverage subproses hanya sah di Linux, jadi pakai WSL Ubuntu atau runner GitHub lewat branch kerja (push dengan persetujuan pemilik). Perintah:
  `pip install -r server/requirements.txt -r requirements-dev.txt && python scripts/coverage_hook.py install && COVERAGE_PROCESS_START=$PWD/server/.coveragerc COVERAGE_FILE=$PWD/.covdata/.coverage python scripts/run_suites.py --mode sqlite && python scripts/coverage_gate.py .covdata`
  Catat persen total dan persen per modul kritis di pesan commit.
- [ ] **Step 4: Tetapkan ambang.** `fail_under` diisi persen total terukur yang dibulatkan ke bawah ke bilangan bulat. Untuk setiap modul kritis di bawah 90%, tambahkan pemeriksaan yang menguji cabang yang belum tersentuh (lihat `show_missing`) sampai mencapai 90%. Tes harus memeriksa perilaku nyata: keluaran, status HTTP, atau isi DB. Tes yang sekadar memanggil fungsi tidak dihitung.
- [ ] **Step 5: Jalankan ulang Step 3.** Expected: `coverage_gate.py` keluar dengan kode 0.
- [ ] **Step 6: Commit.** `git commit -m "test(ci): gerbang cakupan server dengan ambang modul kritis"`

### Task 5: Gerbang tipe dan cakupan `web/`

**Files:**
- Modify: `web/package.json`, `web/vitest.config.ts`, berkas tes di `web/lib/**` yang kurang

**Interfaces:**
- Produces:
  - Skrip npm `"typecheck": "tsc --noEmit"` dan `"test:coverage": "vitest run --coverage"`.
  - devDependency `@vitest/coverage-v8` dengan versi yang sama persis dengan `vitest`.
  - `vitest.config.ts` coverage:
    - `provider: "v8"`, `include: ["lib/**/*.ts"]`, `exclude: ["lib/**/*.test.ts"]`.
    - `thresholds`: global `{ lines: 90, branches: 90, functions: 90, statements: 90 }`, ditambah per pola `"lib/http.ts"`, `"lib/errors.ts"`, `"lib/device-auth.ts"`, `"lib/services/time.ts"` masing-masing `{ lines: 100, branches: 100, functions: 100, statements: 100 }`.
  - `lib/services/devices.ts` dan `lib/services/events.ts` dikecualikan dari ambang Vitest, karena gerbangnya suite kontrak mode `nextjs`. Tulis ini sebagai komentar satu baris di config.

- [ ] **Step 1: Pasang dan konfigurasi.** Run: `npm --prefix web install -D @vitest/coverage-v8@<versi vitest>`.
- [ ] **Step 2: Jalankan.** Run: `npm --prefix web run typecheck`, lalu `npm --prefix web run test:coverage` dengan `TEST_DATABASE_URL` ke cluster uji. Expected: kode keluar 0. Bila ada ambang yang gagal, tambah tes perilaku di berkas `*.test.ts` yang bersangkutan sampai lolos. Ambang tidak boleh diturunkan.
- [ ] **Step 3: Commit.** `git commit -m "test(web): typecheck dan ambang cakupan Vitest"`

### Task 6: Android: wrapper, tes unit penandatangan, dan lint

**Files:**
- Create: `android/gradle/wrapper/gradle-wrapper.jar` (dibuat oleh `gradle wrapper`), `android/app/src/main/java/id/qrislistener/app/api/Signing.kt`, `android/app/src/test/java/id/qrislistener/app/api/SigningTest.kt`, `android/app/lint-baseline.xml`
- Modify: `android/app/src/main/java/id/qrislistener/app/api/ApiClient.kt:84-100`, `android/app/build.gradle.kts`

**Interfaces:**
- Produces:
  - `object Signing { fun signature(secret: ByteArray, ts: String, method: String, path: String, body: String): String }`.
    - Hasilnya HMAC-SHA256 hex huruf kecil atas `"$ts\n$method\n$path\n$body"`, dengan body di-encode sebagai UTF-8.
    - `ApiClient.doSigned` memanggil fungsi ini, bukan menghitung sendiri.
  - `build.gradle.kts`:
    - `testImplementation("junit:junit:4.13.2")`.
    - `lint { baseline = file("lint-baseline.xml"); abortOnError = true; checkReleaseBuilds = true }`.

- [ ] **Step 1: Tulis tes yang gagal** `SigningTest.kt` dengan vektor yang sama seperti server Python dan Next.js:

```kotlin
val k = "k".repeat(32).toByteArray()
assertEquals("614f86ec3c9d55a3936b8960f39aa874a0926e0f4a983f44a07dcc3d29808235",
    Signing.signature(k, "1766102400", "POST", "/v1/listener/heartbeat", "{\"a\":1}"))
assertEquals("f986c142567f3a16282dbb12b9d10710b6410709832885b943b0da1fb1b7dea5",
    Signing.signature(k, "1766102400", "POST", "/v1/listener/heartbeat", "{\"t\":\"Gorengan Léon\"}"))
```

- [ ] **Step 2: Buat wrapper.** Run, di folder `android/`: `gradle wrapper --gradle-version 8.9`. Pakai Gradle 8.9 dari distribusi resmi. Jalankan, pastikan gagal: `./gradlew testDebugUnitTest`. Expected: kompilasi gagal karena `Signing` belum ada.
- [ ] **Step 3: Implementasikan `Signing`** dan alihkan `ApiClient.doSigned` ke sana. Run: `./gradlew testDebugUnitTest`. Expected: `BUILD SUCCESSFUL`.
- [ ] **Step 4: Baseline lint.** Run: `./gradlew updateLintBaseline`, lalu `./gradlew lintDebug assembleDebug`. Expected: `BUILD SUCCESSFUL`. Baseline di-commit agar temuan baru membuat CI gagal.
- [ ] **Step 5: Commit.** `git commit -m "test(android): wrapper Gradle, tes vektor HMAC, dan baseline lint"`

### Task 7: Workflow `ci.yml`

**Files:**
- Create: `.github/workflows/ci.yml`, `scripts/check_workflows.py`, `scripts/test_check_workflows.py`

**Interfaces:**
- Consumes: Task 1 sampai 6.
- Produces:
  - Trigger: `pull_request` (cabang `main`), `push` (cabang `main`), `workflow_dispatch`.
  - `concurrency: { group: ci-${{ github.ref }}, cancel-in-progress: true }`.
  - Job berikut, masing-masing dengan `timeout-minutes`:
    - `lint`: checkout dengan `fetch-depth: 0`, `ruff check .`, `python scripts/check_em_dash.py "origin/$BASE_REF"` (hanya pada PR, dengan `env: BASE_REF: ${{ github.base_ref }}`; nilainya tidak diinterpolasi di `run:`), actionlint, `zizmor .github/workflows`, hadolint `Dockerfile`, `python scripts/check_workflows.py`, dan semua `scripts/test_*.py`.
    - `python-sqlite`: Python 3.12, Node 24, PHP 8.3, hook coverage. Menjalankan `python scripts/run_suites.py --mode sqlite`, lalu `python scripts/coverage_gate.py .covdata`, dan mengunggah laporan coverage HTML sebagai artefak.
    - `python-postgres`: service `postgres:17` (`POSTGRES_PASSWORD: postgres`, `POSTGRES_DB: qris_test`, health check `pg_isready` dengan interval 5 detik dan 10 percobaan). Menjalankan `--mode postgres`.
    - `web`: Node 24 dengan cache npm, `npm ci`, `typecheck`, `test:coverage` dengan service Postgres, dan `NEXT_TELEMETRY_DISABLED=1 npm run build`. Lalu Python 3.12 dan `python scripts/run_suites.py --mode nextjs`.
    - `android`: Temurin 17, `gradle/actions/setup-gradle`, validasi wrapper, `./gradlew testDebugUnitTest lintDebug assembleDebug`, dan unggah APK debug sebagai artefak dengan retensi 7 hari.
    - `docs-sdk`: `python docs-site/check_docs.py`, `node --check sdk/node/qris-listener.js`, `php -l sdk/php/QrisListener.php`, `php -l sdk/wordpress/qris-listener-woocommerce.php`.
    - `docker`: `docker build -t qristrack:ci .`, jalankan container dengan `-e ALLOW_REGISTRATION=0`, tunggu `GET /healthz` bernilai 200 paling lama 30 detik, lalu hentikan.
    - `ci-ok`: `needs` semua job di atas, `if: always()`, gagal bila ada job yang hasilnya bukan `success`.
  - `check_workflows.py`:
    - `violations(path: str, text: str) -> list[str]`, memeriksa:
      - `uses:` tanpa SHA 40 karakter (kecuali `./` lokal);
      - `pull_request_target`;
      - `continue-on-error: true`;
      - `|| true`;
      - `secrets.` di `ci.yml`;
      - `${{ github.event.` di dalam blok `run:`;
      - `actions/checkout` tanpa `persist-credentials: false`.
    - CLI memindai `.github/workflows/*.yml` dan keluar dengan kode 1 bila ada pelanggaran.

- [ ] **Step 1: Tulis tes yang gagal** `scripts/test_check_workflows.py`:

```python
check("tag tanpa SHA ditolak", violations("ci.yml", "    - uses: actions/checkout@v4\n") != [])
check("SHA penuh diterima", violations("ci.yml",
      "    - uses: actions/checkout@" + "a" * 40 + " # v4\n      with:\n        persist-credentials: false\n") == [])
check("pull_request_target ditolak", violations("x.yml", "on: pull_request_target\n") != [])
check("event di run ditolak", violations("x.yml", "      run: echo ${{ github.event.pull_request.title }}\n") != [])
check("|| true ditolak", violations("x.yml", "      run: pytest || true\n") != [])
```

- [ ] **Step 2: Implementasikan `check_workflows.py`.** Jalankan tesnya. Expected: `Semua 5 pemeriksaan lolos.`
- [ ] **Step 3: Tulis `ci.yml`.** Isi setiap SHA dengan commit rilis terbaru action itu saat dikerjakan. Cari lewat `gh api repos/<owner>/<repo>/git/ref/tags/<tag>`; untuk tag beranotasi, ambil commit-nya.
- [ ] **Step 4: Validasi lokal.** Run: `python scripts/check_workflows.py`, `actionlint`, `zizmor .github/workflows`. Expected: semuanya tanpa temuan.
- [ ] **Step 5: Commit.** `git commit -m "ci: workflow tes, lint, cakupan, dan build"`

### Task 8: Workflow keamanan, Dependabot, dan kebijakan keamanan

**Files:**
- Create: `.github/workflows/codeql.yml`, `.github/workflows/security.yml`, `.github/dependabot.yml`, `.github/zap-rules.tsv`, `.gitleaks.toml`, `SECURITY.md`

**Interfaces:**
- Produces:
  - `codeql.yml`:
    - Trigger: `pull_request`, `push` ke `main`, dan `schedule` mingguan `"0 2 * * 1"`.
    - Matriks `language: [python, javascript-typescript, java-kotlin, actions]`, `build-mode: none` kecuali `java-kotlin`, yang memakai `manual` dengan Temurin 17 dan `./gradlew assembleDebug`.
    - `queries: security-extended`.
    - Izin job: `security-events: write`, `contents: read`, `actions: read`.
  - `security.yml`:
    - Trigger: `pull_request`, `push` ke `main`, `schedule` harian `"0 3 * * *"`, dan `workflow_dispatch`.
    - `dependency-review` (hanya PR): `fail-on-severity: moderate`, `comment-summary-in-pr: never`.
    - `pip-audit`: `pip-audit -r server/requirements.txt -r requirements-dev.txt --strict`.
    - `npm-audit`: `npm ci && npm audit --audit-level=moderate` di `web/`.
    - `gitleaks`: binari CLI rilis resmi yang checksum-nya diverifikasi, dijalankan `gitleaks git --redact --exit-code 1` atas seluruh riwayat (`fetch-depth: 0`).
    - `trivy`: build image, lalu `trivy image --severity CRITICAL,HIGH --ignore-unfixed --exit-code 1 qristrack:ci`, ditambah `trivy config --exit-code 1 .`.
    - `zap-baseline` (hanya `schedule` dan `workflow_dispatch`): jalankan container server, lalu ZAP baseline ke `http://localhost:8791` dengan aturan dari `.github/zap-rules.tsv` dan `fail_action` aktif. Laporan diunggah sebagai artefak.
    - `security-ok`: agregat dengan `if: always()`. Job yang dilewati karena trigger-nya memang tidak berlaku dihitung lolos; job lain wajib `success`.
  - `dependabot.yml`:
    - `pip` (`/` dan `/server`), `npm` (`/web`), `gradle` (`/android`), `github-actions` (`/`), `docker` (`/`).
    - Jadwal mingguan, batas `open-pull-requests-limit: 5`.
    - Grup `minor-dan-patch` per ekosistem.
  - `.gitleaks.toml`: `[extend] useDefault = true` dan `allowlist` hanya untuk nilai uji yang memang palsu di `server/test_*.py` dan `mcp/test_mcp.py`, dengan pola paling sempit yang mungkin. Jangan pernah mengecualikan seluruh folder.
  - `SECURITY.md` (bahasa Indonesia): laporkan lewat GitHub private vulnerability reporting, bukan issue publik; versi yang didukung adalah `main`; target respons 7 hari.

- [ ] **Step 1: Tulis berkasnya.** SHA dipatok seperti di Task 7.
- [ ] **Step 2: Jalankan pemeriksa lokal.**
  - `python scripts/check_workflows.py`, `actionlint`, `zizmor .github/workflows`. Expected: tanpa temuan.
  - `gitleaks git --redact` lokal. Expected: tanpa temuan; bila ada temuan, telusuri dulu sebelum menambah `allowlist`.
  - `pip-audit -r server/requirements.txt -r requirements-dev.txt --strict` dan `npm --prefix web audit --audit-level=moderate`. Expected: kode keluar 0. Bila ada kerentanan, naikkan versinya. Jangan menambah pengecualian.
- [ ] **Step 3: Commit.** `git commit -m "ci: CodeQL, audit dependensi, gitleaks, Trivy, ZAP, dan Dependabot"`

### Task 9: Uji di GitHub dan pengaturan repositori

**Files:**
- Modify: `README.md` (badge `ci.yml`, `codeql.yml`, dan `security.yml`, plus satu paragraf "Pengujian" yang menyebut `python scripts/run_suites.py --mode sqlite`)

- [ ] **Step 1: Commit README.** `git commit -m "docs: badge CI dan cara menjalankan semua suite"`
- [ ] **Step 2: Push cabang dan buka PR draf**, setelah pemilik setuju. Expected:
  - `ci-ok` dan `security-ok` hijau.
  - CodeQL keempat bahasa hijau.
  - Artefak coverage dan APK debug tersedia.
- [ ] **Step 3: Uji bahwa gerbangnya benar-benar menolak.** Di commit sementara pada cabang itu, ubah satu `check()` agar gagal (misalnya ubah nilai harapan di `test_contract_dasar.py`), lalu tambahkan satu baris berisi U+2014. Push. Expected: `python-sqlite` merah, `lint` merah, dan `ci-ok` merah. Setelah itu revert commit tersebut dan push lagi sampai hijau.
- [ ] **Step 4: Pengaturan yang hanya bisa dilakukan pemilik** (Settings repo, atau `gh api` dengan akun admin):
  - Ruleset untuk `main`:
    - wajib lewat PR;
    - check wajib: `ci-ok`, `security-ok`, `Analyze (python)`, `Analyze (javascript-typescript)`, `Analyze (java-kotlin)`, `Analyze (actions)`;
    - cabang harus up to date sebelum merge;
    - aturan "Require code scanning results": tool CodeQL, security alerts pada High atau lebih tinggi, alerts pada Errors; nama check CodeQL yang wajib adalah `Analyze (python)`, `Analyze (javascript-typescript)`, `Analyze (java-kotlin)`, dan `Analyze (actions)` (bersama `ci-ok` dan `security-ok`);
    - force push dan penghapusan cabang diblokir.
  - Secret scanning dan push protection aktif.
  - Private vulnerability reporting aktif.
  - Dependabot alerts dan security updates aktif.
  - Actions:
    - izin `GITHUB_TOKEN` bawaan read-only;
    - "Require approval for all outside collaborators" untuk workflow dari fork;
    - hanya action dari GitHub, pembuat terverifikasi, dan daftar yang dipakai di workflow.
- [ ] **Step 5: Merge PR**, setelah pemilik setuju dan semua check hijau.
