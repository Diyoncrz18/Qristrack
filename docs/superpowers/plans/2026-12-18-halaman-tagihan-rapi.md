# Rencana Eksekusi: Merapikan Halaman Tagihan (/invoices)

> **Untuk agen pelaksana:** WAJIB memakai sub-skill superpowers:subagent-driven-development (disarankan) atau superpowers:executing-plans untuk menjalankan rencana ini tugas demi tugas. Langkah memakai kotak centang (`- [ ]`) untuk pelacakan.

**Tujuan:** Halaman `/invoices` rapi dan mudah dipindai: kepala kartu bergaya dasbor, filter status dengan jumlah, tabel 3 kolom yang muat di HP, penanda mode uji, dan paginasi 25 per halaman.

**Arsitektur:** Handler `GET /invoices` di `server/http_app.py` membaca `?status=` dan `?page=` lewat satu fungsi parser, lalu memakai hasil yang sama untuk HTML dan JSON polling. `invoices_page` di `server/templates.py` merender baris lewat helper `_invoice_row` dan memakai komponen yang sudah ada (`.card-h`, `.filter`, `.sub`, `status_badge`, `_empty_state`, `_poll_script`).

**Tech stack:** Python stdlib (http.server), HTML f-string, satu string `CSS` global, SQLite atau Postgres lewat adaptor `db`.

**Spesifikasi:** Tidak ada dokumen terpisah. Acuannya permintaan pengguna 2026-12-18 ("rapikan halaman /invoices") dan bagian **Temuan** di bawah.

## Batasan Global

- Teks UI berbahasa Indonesia. Teks baru tidak boleh memakai tanda pisah panjang (em dash).
- Tanpa dependensi baru. HTML tetap f-string di `server/templates.py`, gaya tetap di string `CSS`.
- SQL baru harus jalan di SQLite dan Postgres (placeholder `?`, tanpa fungsi khusus salah satu basis data). `test_db_compat.py` harus tetap lulus.
- CSP tidak boleh dilonggarkan.
- Jangan sentuh data live `C:\MY FOLDER\QRIS-TRACKING\data` dan jangan pakai port 8791 untuk uji.
- Branch: mulai dari `main` setelah PR #3 (halaman QRIS) di-merge, karena rencana ini memakai kelas `.mono`, `.card-sub` dan `.card-h .badge` dari PR itu. Kalau PR #3 belum di-merge, cabangkan dari `feat/halaman-qris-rapi`. Nama branch: `feat/halaman-tagihan-rapi`.
- Tes dijalankan dari folder `server`: `python test_e2e.py`, `python test_api_v2.py`, `python test_superior.py`, `python test_db_compat.py`, `python test_parity.py`. `check()` memakai `assert`, jadi pemeriksaan gagal pertama menghentikan skrip. Kegagalan lama yang boleh tetap ada: `test_parity` "SDK Node bekerja" (path Windows).
- Commit tanpa trailer co-author atau atribusi AI.

## Temuan (keadaan sekarang)

1. Penjelasan kode unik panjang (dengan em dash) mendahului tabel, dan tombol "+ Buat tagihan" ada di badan kartu, tidak memakai pola `.card-h` seperti dasbor dan halaman QRIS.
2. 100 tagihan terbaru tampil sekaligus (`LIMIT 100`), tanpa paginasi dan tanpa tanda ada data lebih lama. Dengan 42 data, tinggi halaman sudah 2459 px.
3. Tidak ada filter status, padahal tagihan Menunggu yang paling perlu dipantau.
4. Enam kolom (Nominal, Kode unik, Total bayar terpisah). Di HP tabel harus digeser, dan angka rata kiri tanpa angka tabular.
5. Tagihan mode uji (`livemode=0`) tidak dibedakan dari tagihan sungguhan.
6. Batas waktu tagihan Menunggu dan waktu lunas tidak terlihat.
7. Ekspor CSV (`/invoices/export.csv`) ada, tetapi hanya ditautkan dari halaman Analitik.
8. Polling `_poll_script` memakai `/invoices?format=json` tanpa filter, jadi daftar JSON tidak sama dengan yang tampil bila nanti ada filter atau halaman.

## Fokus Tinjauan

1. `?page=` raksasa (`99999999999999999999`) atau bukan angka (`abc`): halaman tetap 200 dan menampilkan halaman 1, bukan 500 karena OverflowError saat binding SQLite. Tes di Tugas 1.
2. `?status=` tak dikenal (`bukan`): diperlakukan seperti Semua, tanpa galat SQL. Tes di Tugas 1.
3. Deskripsi berisi HTML atau sangat panjang: di-escape dan tidak melebarkan tabel di HP. Tes escape di Tugas 2, lebar dicek di Tugas 3.
4. Tagihan berstatus `paid` dengan `paid_at` kosong (data lama): tidak boleh tampil "Dibayar None". Tes di Tugas 2.
5. Polling saat filter aktif: URL polling membawa `status` dan `page` yang sama, sehingga perubahan status baris yang tampil tetap memicu muat ulang. Tes di Tugas 2.

---

### Tugas 1: Filter status dan paginasi di server

**Berkas:**
- Ubah: `server/http_app.py` (handler `if path == "/invoices" and method == "GET":`, sekitar baris 1673)
- Tes: `server/test_e2e.py` (blok baru tepat sebelum `print(f"\nSemua {len(PASS)} pemeriksaan lolos.")`, pada indentasi yang sama dengan baris itu)

**Antarmuka:**
- Menghasilkan, di tingkat modul `http_app.py`:
  - `INVOICES_PER_PAGE = 25`
  - `INVOICE_STATUSES = ("pending", "paid", "expired", "cancelled")`
  - `def invoice_list_params(query: str) -> tuple[str | None, int]`: menerima query string mentah, mengembalikan `(status, page)`. `status` hanya salah satu dari `INVOICE_STATUSES`, selain itu `None`. `page` bilangan bulat 1 sampai 10_000; bukan angka atau di luar rentang menjadi 1.
- Handler HTML memanggil `tpl.invoices_page(session, rows, status=status, page=page, has_next=has_next, counts=counts)` (signature didefinisikan di Tugas 2).
  - `counts`: `dict[str, int]` dari `SELECT status, COUNT(*) AS n FROM invoices WHERE merchant_id=? GROUP BY status`.
- JSON (`?format=json`) mengembalikan `{"invoices": [...], "has_next": bool}` untuk baris yang sama dengan HTML. Bentuk tiap item tetap `{"id", "status", "paid_at"}`.

- [ ] **Langkah 1: Tulis tes yang gagal.** Di blok baru `test_e2e.py`, sisipkan 30 tagihan `cancelled` lewat `testdb.execute`.
  - Merchant: `_mid` diambil dengan `testdb.query("SELECT merchant_id FROM invoices WHERE id=?", (invoice["id"],))`.
  - Kolom: `id=f"inv-hal-{i:02d}"`, `amount=990000`, `unique_code=i+1`, `payable=990001+i`, `description=f"Halaman uji {i}"`, `status="cancelled"`, `created_at=expires_at=now_ms-(i+1)*60000`, `livemode=1`.
  - Status `cancelled` dan payable 99xxxx dipilih agar tidak pernah dicocokkan dengan notifikasi.
  - Pemeriksaan (`status, body = req("GET", ...)`, lalu `json.loads(body)`):

```python
check("tagihan: halaman 1 berisi 25", len(d1["invoices"]) == 25 and d1["has_next"] is True)
check("tagihan: halaman 2 tidak tumpang tindih",
      not {x["id"] for x in d1["invoices"]} & {x["id"] for x in d2["invoices"]})
check("tagihan: filter status cancelled",
      len(dc["invoices"]) == 25 and all(x["status"] == "cancelled" for x in dc["invoices"]))
check("tagihan: status tak dikenal = semua", len(dx["invoices"]) == 25)
check("tagihan: page raksasa tidak 500", st_big == 200 and len(dbig["invoices"]) == 25)
check("tagihan: page bukan angka = halaman 1",
      st_abc == 200 and [x["id"] for x in dabc["invoices"]] == [x["id"] for x in d1["invoices"]])
```

  URL berturut-turut: `/invoices?format=json`, `...&page=2`, `...&status=cancelled`, `...&status=bukan`, `...&page=99999999999999999999`, `...&page=abc`.

- [ ] **Langkah 2: Jalankan dan pastikan gagal.** `python test_e2e.py` berhenti dengan `GAGAL tagihan: halaman 1 berisi 25`, karena sekarang semua baris (hingga 100) dikembalikan dan `has_next` tidak ada.

- [ ] **Langkah 3: Implementasikan.**
  - Buat `invoice_list_params` dengan `parse_qs`. Ambil nilai pertama, lalu `int()` di dalam `try`. Rentang dicek sebelum dipakai untuk OFFSET.
  - Di handler, susun `where = "merchant_id=?"` plus `" AND status=?"` bila ada status.
  - Query: `ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?` dengan `INVOICES_PER_PAGE + 1` dan `(page-1)*INVOICES_PER_PAGE`. Hasilnya `has_next = len(rows) > INVOICES_PER_PAGE`, lalu potong menjadi 25 baris.
  - Query `counts` hanya untuk HTML.

- [ ] **Langkah 4: Jalankan dan pastikan lulus.** `python test_e2e.py` mencetak `OK tagihan: ...` untuk enam pemeriksaan dan `Semua N pemeriksaan lolos.` Jalankan juga `python test_db_compat.py`: lulus.

- [ ] **Langkah 5: Commit.** `git add server/http_app.py server/test_e2e.py`, lalu `git commit -m "feat(tagihan): filter status dan paginasi 25 per halaman"`.

### Tugas 2: Tampilan daftar tagihan

**Berkas:**
- Ubah: `server/templates.py` (`invoices_page`, sekitar baris 1533; string `CSS` di dekat blok `/* --- halaman QRIS --- */`)
- Tes: `server/test_e2e.py` (lanjutan blok dari Tugas 1)

**Antarmuka:**
- Memakai dari Tugas 1: argumen `status`, `page`, `has_next` dan `counts` dari handler.
- Menghasilkan:
  - `def invoices_page(session, invoices: list, status: str | None = None, page: int = 1, has_next: bool = False, counts: dict | None = None) -> str`
  - `def _invoice_row(i) -> str`: satu `<tr>` dengan tiga sel.

**Isi yang dipatok:**
- **Kepala kartu:** `<section class="card inv-card">` dengan `.card-h` berisi `<h3>{_ICON_LIST}Daftar tagihan</h3>`. Di sisi kanan ada `<div class="card-h-actions">` dengan `<a class='btn ghost sm' href='/invoices/export.csv'>Unduh CSV</a>` dan `<a class='btn sm' href='/invoices/new'>+ Buat tagihan</a>`.
- **Subjudul** (`.muted.card-sub`): "Total bayar adalah nominal ditambah kode unik Rp1 sampai Rp999, supaya pembayaran cocok otomatis ke tagihan yang benar."
- **Filter:** `<nav class="filter" aria-label="Saring status tagihan">` dengan tautan Semua, Menunggu, Lunas, Kedaluwarsa, Dibatalkan.
  - Tiap tautan memuat `<span class="count">N</span>` dari `counts`. Semua memakai jumlah total.
  - Tautan aktif memakai `aria-current="page"`. `href` Semua adalah `/invoices`, yang lain `/invoices?status=<nilai>`.
- **Kolom:** `Tagihan`, `Total bayar` (rata kanan), `Status`.
  - Sel Tagihan: tautan deskripsi (fallback `id[:8]`), `<span class='sub'>{ts(created_at)}</span>`, dan `<span class='badge'>Uji</span>` bila `livemode` bernilai 0.
  - Sel Total bayar: `<td class='num'>{rp(payable)}<span class='sub'>{rp(amount)} + kode {unique_code}</span></td>`.
  - Sel Status: `status_badge(status)` lalu `.sub` "Berlaku sampai {ts(expires_at)}" untuk `pending`, atau "Dibayar {ts(paid_at)}" untuk `paid` bila `paid_at` ada. Status lain tanpa `.sub`.
- **Paginasi:** `<nav class="pager" aria-label="Halaman tagihan">`.
  - Isi: "Halaman {page}", tautan "Sebelumnya" bila `page > 1`, dan "Berikutnya" bila `has_next`.
  - Tautan mempertahankan `status`. Halaman 1 tidak memakai parameter `page`, dan `&` di atribut ditulis `&amp;`.
  - Contoh: `/invoices?status=cancelled&amp;page=2`.
- **Keadaan kosong:**
  - Tanpa tagihan sama sekali: `_empty_state` lama dipertahankan.
  - Filter tanpa hasil: `_empty_state(_ICON_LIST, "Tidak ada tagihan di sini", "Belum ada tagihan dengan status ini.", "/invoices", "Lihat semua tagihan")`.
- **Polling:** URL `_poll_script` adalah `/invoices?format=json`, ditambah `&status=<nilai>` dan `&page=<n>` bila bukan default.
- **CSS:**
  - `.num` (th dan td): rata kanan, `font-variant-numeric:tabular-nums`.
  - `.card-h-actions`: flex dengan gap 8px.
  - `.filter .count`: angka kecil `--ink-2`.
  - `.pager`: flex dengan space-between dan `margin-top:12px`.
  - Tautan deskripsi: `overflow-wrap:anywhere`.
  - `@media (max-width:720px){.inv-card table{min-width:0}}`.
  - `@media (max-width:560px)`: `.card-h` boleh membungkus, dengan tombol aksi turun ke baris kedua.

- [ ] **Langkah 1: Tulis tes yang gagal.** Lanjutkan blok di `test_e2e.py`.
  - Siapkan data dengan `testdb.execute`:
    - `UPDATE invoices SET livemode=0 WHERE id='inv-hal-00'`.
    - `UPDATE invoices SET description='<b>tebal</b>' WHERE id='inv-hal-01'`.
    - Sisipkan satu tagihan `id='inv-hal-lunas'`, `status='paid'`, `paid_at=NULL`, `payable=990999`, `description='Halaman uji lunas'`, `created_at=now_ms`.
  - Pemeriksaan:

```python
check("tagihan: tab Semua aktif", 'href=\'/invoices\' aria-current="page"' in h_all)
check("tagihan: tombol unduh CSV", "/invoices/export.csv" in h_all)
check("tagihan: tautan halaman berikut membawa filter", "/invoices?status=cancelled&amp;page=2" in h_c1)
check("tagihan: penanda mode uji", ">Uji</span>" in h_c1)
check("tagihan: deskripsi di-escape", "&lt;b&gt;tebal" in h_c1 and "<b>tebal" not in h_c1)
check("tagihan: lunas tanpa paid_at", "Halaman uji lunas" in h_paid and "Dibayar None" not in h_paid)
check("tagihan: polling membawa filter", "format=json&status=cancelled" in h_c1)
```

  URL: `h_all` dari `/invoices`, `h_c1` dari `/invoices?status=cancelled`, `h_paid` dari `/invoices?status=paid`.

  Cocokkan string tab Semua dengan markup yang benar-benar dipakai. Rencana ini mematok `href='/invoices' aria-current="page"`.

- [ ] **Langkah 2: Jalankan dan pastikan gagal.** `python test_e2e.py` berhenti di `GAGAL tagihan: tab Semua aktif`.

- [ ] **Langkah 3: Implementasikan** `invoices_page`, `_invoice_row` dan CSS sesuai isi yang dipatok di atas. Tabel tetap `<table>` polos supaya dibungkus `table-wrap` oleh `layout()`.

- [ ] **Langkah 4: Jalankan dan pastikan lulus.** Kelima suite lulus, kecuali kegagalan lama `test_parity` "SDK Node bekerja".

- [ ] **Langkah 5: Commit.** `git add server/templates.py server/test_e2e.py`, lalu `git commit -m "feat(tagihan): rapikan daftar tagihan bergaya dasbor"`.

### Tugas 3: Verifikasi di browser

**Berkas:** tidak ada perubahan kode, kecuali perbaikan dari temuan langkah ini (commit terpisah).

- [ ] **Langkah 1: Jalankan server pratinjau** dengan database di scratchpad pada port 8795 (bukan 8791), lalu buka `/invoices`.
- [ ] **Langkah 2: Desktop 1440 px, tema gelap dan terang.** Periksa:
  - Kepala kartu sejajar dengan halaman QRIS.
  - Angka Total bayar rata kanan.
  - Tab aktif terlihat jelas.
  - Paginasi muncul saat data lebih dari 25.
- [ ] **Langkah 3: HP 375 px.** `document.documentElement.scrollWidth === clientWidth`, dan `.inv-card .table-wrap` tidak perlu digeser, termasuk dengan deskripsi 120 karakter tanpa spasi.
- [ ] **Langkah 4: Polling.** Dengan filter Menunggu aktif, ubah status satu tagihan yang tampil di database pratinjau. Halaman harus memuat ulang dalam sekitar 2 detik.
- [ ] **Langkah 5: Perbaiki temuan** (bila ada), jalankan ulang kelima suite, lalu commit `fix(tagihan): ...`.

## Di luar cakupan

- Pencarian teks tagihan.
- Halaman buat tagihan (`/invoices/new`) dan detail tagihan (`/invoices/<id>`).
- Kartu "Tagihan terakhir" di dasbor.
- API v1/v2.
