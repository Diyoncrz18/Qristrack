# Halaman Perangkat Konsisten Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Halaman `/devices` (Perangkat) lebih rapi dan konsisten dengan halaman QRIS dan Tagihan: ringkasan status yang jelas, HP dicabut dipisah dari HP aktif, panduan yang tidak mengganggu, dan kartu pairing yang tidak patah di layar HP.

**Architecture:** Semua perubahan ada di `devices_page()` dan `_device_row()` pada `server/templates.py` (HTML f-string) dan blok CSS `/* --- halaman Perangkat --- */` di string `CSS` file yang sama. Handler di `server/http_app.py` tidak berubah. Tes berupa pemeriksaan `check(...)` di blok `# --- halaman Perangkat ---` pada `server/test_e2e.py`.

**Tech Stack:** Python 3.12 stdlib, HTML f-string, CSS global, tes skrip kustom (`python server/test_e2e.py`).

**Spec:** Permintaan pengguna: "buatkan planing eksekusi untuk merapihkan halaman ini [/devices] ... pastikan konsisten dan juga rapih". Temuan pemeriksaan di browser (1440 dan 375 px) menjadi dasar tugas di bawah:
- Badge "0 dari 2 online" di kepala kartu selalu abu-abu, walau semua HP offline.
- HP yang dicabut tercampur di tabel yang sama dengan HP aktif.
- Kartu "Cara menghubungkan HP" selalu tampil walau HP sudah terhubung.
- Kartu pairing di 375 px: alamat server `http://127.0.0.1:8795` patah di tengah angka ("879" / "5"), dan langkah "1. ... · 2. ... · 3. ..." membungkus berantakan di tengah.
- Setelah klik "Hubungkan HP", URL menjadi `/devices/pair-code` (hasil POST), jadi reload memunculkan dialog kirim ulang formulir.

## Global Constraints

- Bahasa UI Indonesia. Jangan pernah memakai em dash (U+2014) di kode, teks UI, komentar, commit, atau deskripsi PR. Tanda pisah panjang lama di judul aplikasi (mis. "Perangkat — QRISTrack") bukan bagian tugas ini; biarkan.
- File `server/templates.py` dan `server/test_e2e.py` memakai akhir baris CRLF. Pertahankan.
- Pakai komponen yang sudah ada: `.card`, `.card-h`, `.card-sub`, `.badge` (kelas `online`, `offline`), `.btn`, `.ghost`, `.sub`, `.muted`, `_empty_state()`. Jangan menambah dependensi.
- CSS baru hanya di blok `/* --- halaman Perangkat --- */` (sekitar baris 372 sampai 410).
- Jangan mengubah perilaku server: rute, CSRF, form cabut, JSON `/devices?format=json`, dan polling status tetap sama.
- Jangan menyentuh `C:\MY FOLDER\QRIS-TRACKING\data`, jangan memakai port 8791 (produksi) atau 8795 (pratinjau sesi utama).
- Commit tanpa trailer atau footer atribusi AI (tanpa "Co-Authored-By"). Jangan push, jangan buka PR, jangan merge: itu keputusan pengguna.

## Review Focus

1. Tabel HP dicabut tanpa baris judul: CSS layar sempit menyembunyikan `.dev-card tr:first-child`, jadi HP dicabut pertama ikut hilang di 375 px. Tabel lipatan wajib punya baris judul yang sama. Dikunci tes Task 1 (`count('<th scope="col">Perangkat</th>') == 2`) dan pemeriksaan visual Task 3.
2. Polling status memuat ulang halaman bila jumlah HP berubah. Snapshot harus tetap berisi semua HP termasuk yang dicabut, kalau tidak halaman memuat ulang terus. Dikunci tes Task 1 (`'"dev-4": "revoked"'` ada di HTML lengkap).
3. Nama HP sangat panjang (100 karakter) di dalam lipatan dicabut tetap terpotong dua baris, tidak melebarkan halaman. Pemeriksaan visual Task 3.
4. Badge ringkasan berwarna harus terbaca di tema gelap. Pemeriksaan visual Task 3.
5. Reload saat kartu pairing terbuka: tidak ada dialog kirim ulang formulir; halaman kembali ke daftar `/devices`. Dikunci tes Task 2 dan pemeriksaan manual Task 3.

---

### Task 1: Daftar HP (ringkasan berwarna, HP dicabut dipisah, panduan kondisional)

**Files:**
- Modify: `server/templates.py` (`_device_row` sekitar baris 1929, `devices_page` sekitar baris 1949, CSS blok Perangkat)
- Test: `server/test_e2e.py` (blok `# --- halaman Perangkat ---`, sekitar baris 1545 sampai 1583)

**Interfaces:**
- Produces: `_online_summary(online: int, active: int) -> str` di `server/templates.py`. Mengembalikan `""` bila `active == 0`; selain itu `<span class='badge {kelas}'>{online} dari {active} online</span>` dengan kelas `online` bila `online == active`, `offline` bila `online == 0`, dan tanpa kelas tambahan (`<span class='badge'>`) bila sebagian.
- Produces: penanda HTML `<details class='dev-revoked'>` dengan `<summary>HP dicabut ({n})</summary>` yang dipakai Task 3.

- [ ] **Step 1: Tulis tes yang gagal**

Tambahkan setelah `check("perangkat: daftar tanpa tanda pisah panjang", ...)`:

```python
    check("perangkat: ringkasan sebagian online netral",
          "<span class='badge'>1 dari 3 online</span>" in _hd1)
    _hd_off = _isi(_tpl_tgl.devices_page(_sess_dev, [_dev(5, last_seen_at=None)]))
    check("perangkat: ringkasan semua offline berwarna",
          "<span class='badge offline'>0 dari 1 online</span>" in _hd_off)
    _hd_on = _isi(_tpl_tgl.devices_page(_sess_dev, [_dev(6)]))
    check("perangkat: ringkasan semua online berwarna",
          "<span class='badge online'>1 dari 1 online</span>" in _hd_on)
    check("perangkat: HP dicabut dalam lipatan terpisah",
          "<details class='dev-revoked'>" in _hd1 and "HP dicabut (1)" in _hd1
          and _hd1.index("HP 3") < _hd1.index("<details class='dev-revoked'>") < _hd1.index("HP 4"))
    check("perangkat: lipatan dicabut punya baris judul",
          _hd1.count('<th scope="col">Perangkat</th>') == 2)
    check("perangkat: tanpa HP dicabut tanpa lipatan", "dev-revoked" not in _hd_on)
    _hd_rev = _isi(_tpl_tgl.devices_page(_sess_dev, [_dev(7, revoked=1)]))
    check("perangkat: hanya HP dicabut tetap ada empty state",
          "Belum ada HP terhubung" in _hd_rev and "HP dicabut (1)" in _hd_rev
          and "dari 0 online" not in _hd_rev)
    check("perangkat: snapshot polling tetap memuat HP dicabut",
          '"dev-4": "revoked"' in _tpl_tgl.devices_page(_sess_dev, _rows_dev))
    check("perangkat: panduan tampil saat belum ada HP", "Cara menghubungkan HP" in _hd0)
    check("perangkat: panduan disembunyikan saat ada HP aktif",
          "Cara menghubungkan HP" not in _hd1)
    check("perangkat: panduan tampil bila semua HP dicabut",
          "Cara menghubungkan HP" in _hd_rev)
```

- [ ] **Step 2: Jalankan tes, pastikan gagal**

Run: `cd server && python test_e2e.py`
Expected: `GAGAL perangkat: ringkasan semua offline berwarna` lalu AssertionError (cek "sebagian online netral" sudah lolos karena badge lama memang tanpa kelas).

- [ ] **Step 3: Implementasi di `server/templates.py`**

- Tulis `_online_summary(online, active)` sesuai Interfaces dan pakai untuk `head_badge`.
- Pisahkan `devices` menjadi `active` (tidak dicabut) dan `revoked`. Tabel utama hanya berisi `active`; bila `active` kosong pakai `_empty_state` yang sudah ada.
- Bila `revoked` tidak kosong, tambahkan setelah tabel utama (masih di dalam `section.dev-card`): `<details class='dev-revoked'><summary>HP dicabut ({len(revoked)})</summary>` lalu tabel dengan baris judul yang sama persis seperti tabel utama, berisi `_device_row` untuk tiap HP dicabut.
- Kartu "Cara menghubungkan HP" tampil hanya bila `not pair_code and not active`.
- Snapshot `_device_poll_script` tetap dibangun dari semua `devices`.
- CSS di blok Perangkat: `.dev-revoked{margin-top:12px;border-top:1px solid var(--line);padding-top:4px}`, `.dev-revoked summary{cursor:pointer;padding:10px 0;font-size:13px;color:var(--ink-2)}`, `.dev-revoked summary:hover{color:var(--ink)}`. Sesuaikan bila perlu agar selaras dengan jarak `.card-sub` dan tabel.

- [ ] **Step 4: Jalankan tes, pastikan lolos**

Run: `cd server && python test_e2e.py`
Expected: `Semua N pemeriksaan lolos.` termasuk semua cek `perangkat:` lama dan baru.

- [ ] **Step 5: Commit**

```bash
git add server/templates.py server/test_e2e.py
git commit -m "feat(perangkat): ringkasan status berwarna dan HP dicabut dalam lipatan"
```

### Task 2: Kartu pairing rapi di semua lebar

**Files:**
- Modify: `server/templates.py` (cabang `if pair_code:` di `devices_page`, CSS blok Perangkat)
- Test: `server/test_e2e.py` (setelah cek `perangkat: kode pairing tanpa tanda pisah panjang`)

**Interfaces:**
- Consumes: tidak ada dari Task 1.
- Produces: kelas `pair-host` dan daftar `<ol class='pair-steps'>` yang diperiksa di Task 3.

- [ ] **Step 1: Tulis tes yang gagal**

```python
    check("perangkat: langkah pairing berupa daftar bernomor",
          "<ol class='pair-steps'>" in _hd2 and "&nbsp;·&nbsp;" not in _hd2)
    check("perangkat: alamat server di baris sendiri",
          "<p class='muted pair-host'>" in _hd2 and "<code>http://x</code>" in _hd2)
    check("perangkat: URL POST pairing dibersihkan",
          "history.replaceState(null,'','/devices')" in _tpl_tgl.devices_page(
              _sess_dev, _rows_dev, pair_code="ABCD1234",
              pair_link="qrislistener://pair?code=ABCD1234&api=http%3A%2F%2Fx"))
```

- [ ] **Step 2: Jalankan tes, pastikan gagal**

Run: `cd server && python test_e2e.py`
Expected: FAIL di `perangkat: langkah pairing berupa daftar bernomor`.

- [ ] **Step 3: Implementasi di `server/templates.py`**

- Paragraf alamat server menjadi `<p class='muted pair-host'>Alamat server terisi otomatis: <code>{esc(api_host)}</code></p>`. CSS: `.pair-host code{display:inline-block;max-width:100%;overflow-wrap:anywhere;vertical-align:top}` agar alamat pindah baris utuh, tidak patah di tengah angka.
- Ganti `<p class='pair-steps'>1. ... &nbsp;·&nbsp; ...</p>` dengan:
  `<ol class='pair-steps'><li>Pindai QR atau ketik kode di aplikasi</li><li>Izinkan akses notifikasi</li><li>Tunggu HP muncul <b>Online</b> di daftar</li></ol>`
- CSS: `.pair-steps{margin:4px 0 12px;padding-left:20px;font-size:13px;color:var(--ink-2)}` dan `.pair-steps li{margin:2px 0}`. Di `@media (max-width:720px)` (kartu pairing rata tengah): `.pair-steps{display:inline-block;text-align:left}` supaya bloknya di tengah tetapi butirnya rata kiri.
- Baris pertama skrip pairing: `history.replaceState(null,'','/devices');` agar reload atau tombol kembali tidak mengirim ulang POST.

- [ ] **Step 4: Jalankan tes, pastikan lolos**

Run: `cd server && python test_e2e.py`
Expected: `Semua N pemeriksaan lolos.`

- [ ] **Step 5: Commit**

```bash
git add server/templates.py server/test_e2e.py
git commit -m "fix(perangkat): kartu pairing tidak patah di layar HP dan aman di-reload"
```

### Task 3: Pemeriksaan visual dan perapian akhir

**Files:**
- Modify (hanya bila ditemukan masalah): `server/templates.py` blok CSS Perangkat

**Interfaces:**
- Consumes: `.dev-revoked` (Task 1), `.pair-host` dan `.pair-steps` (Task 2).

- [ ] **Step 1: Jalankan server pratinjau terpisah**

Salin DB pratinjau `C:\Users\Asus\AppData\Local\Temp\claude\s\223570012805\scratchpad\preview-db\app.db` ke scratchpad sesi Anda sendiri, lalu dari folder `server` worktree Anda:
`DB_PATH="<salinan>" PORT=8806 HOST=127.0.0.1 ALLOW_REGISTRATION=0 BACKUP_INTERVAL_HOURS=0 python -u main.py` (latar belakang).
Masuk lewat formulir login memakai akun uji di `C:\Users\Asus\AppData\Local\Temp\claude\s\223570012805\scratchpad\preview-db\akun-uji.txt`. Jangan pernah menuliskan isi kata sandinya di chat atau laporan.

- [ ] **Step 2: Periksa setiap keadaan di 1440, 768, dan 375 px, tema terang dan gelap**

Keadaan: daftar dengan HP offline; semua HP online (ubah `last_seen_at` di DB salinan); satu HP dicabut lewat tombol Cabut (lipatan terbuka dan tertutup); kartu pairing (klik Hubungkan HP, lalu reload); keadaan kosong (hapus semua baris `devices` di DB salinan).
Lolos bila: `document.documentElement.scrollWidth === clientWidth` di setiap lebar; alamat server tidak patah di tengah; daftar langkah pairing rata kiri; baris HP dicabut pertama terlihat di 375 px; badge ringkasan terbaca di tema gelap; reload saat pairing kembali ke `/devices` tanpa dialog kirim ulang; jarak dan gaya kepala kartu sama dengan halaman `/qris` dan `/invoices`.

- [ ] **Step 3: Perbaiki temuan (bila ada) di blok CSS Perangkat, lalu ulangi Step 2 untuk keadaan yang terdampak**

- [ ] **Step 4: Jalankan seluruh tes**

Run dari folder `server`: `python test_e2e.py`, `python test_api_v2.py`, `python test_superior.py`, `python test_db_compat.py`, `python test_parity.py`
Expected: semua lolos, kecuali kegagalan lama yang sudah diketahui di `test_parity.py` "SDK Node bekerja" (jalur Windows). Pastikan `grep -c $'\u2014'` pada diff cabang bernilai 0 untuk baris baru.

- [ ] **Step 5: Commit (bila ada perbaikan) dan hentikan server pratinjau port 8806**

```bash
git add server/templates.py
git commit -m "style(perangkat): rapikan jarak dan tampilan hasil pemeriksaan visual"
```
