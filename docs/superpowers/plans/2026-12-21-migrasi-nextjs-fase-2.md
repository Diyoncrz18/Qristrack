# Migrasi Next.js Fase 2: Jalur Pembayaran HP

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Semua endpoint `/v1/listener/*` (pair, events, check, invoices GET/POST, mark-paid, heartbeat) di Next.js menjawab persis seperti server Python, dibuktikan suite kontrak yang lolos di Python SQLite, Python Postgres, dan Next.js.

**Architecture:** Suite kontrak baru `server/test_contract_bayar.py` ditulis lebih dulu dengan server Python sebagai sumber kebenaran. Logika Python yang murni (parser nominal, regex gaya Python, QRIS dinamis, `str()`/`int()`/truthiness Python atas nilai JSON) dipindah ke modul TypeScript yang diuji dengan vektor yang dihasilkan Python (`web/lib/vektor-python.json`). Logika ber-DB dipindah dengan titik commit yang sama dengan Python, tiap titik commit satu `withDb`.

**Tech Stack:** Next.js 16 (App Router, standalone), TypeScript, paket `postgres`, Vitest, Node 24 (`JSON.parse` dengan `context.source`, `String.prototype.isWellFormed/toWellFormed`); Python 3.12 untuk suite kontrak dan generator vektor.

**Spec:** `docs/superpowers/specs/2026-12-19-migrasi-nextjs-design.md`. Rencana fase 1: `docs/superpowers/plans/2026-12-19-migrasi-nextjs-fase-1.md`.

## Global Constraints

- Kontrak HTTP identik dengan server Python: status, header yang dibaca klien, field JSON, kode galat `{"code","message"}`. Byte JSON boleh beda; isi hasil parse harus sama.
- Server Python adalah sumber kebenaran. Bila pemeriksaan kontrak gagal di server Python, yang dibetulkan pemeriksaannya, bukan server Python.
- `server/` tidak diubah kecuali berkas tes `server/test_*.py`. `scripts/run_suites.py` dan `scripts/test_run_suites.py` boleh diubah.
- Next.js tidak pernah menjalankan DDL. Skema dibuat `server/db.py` (`db.init()`).
- Setiap titik `c.commit()` di Python menjadi satu `withDb` terpisah di Next.js; urutannya sama.
- Panjang dan potongan teks dihitung per code point seperti `len()` dan slicing `str` Python (`Array.from(s)`), bukan `s.length`.
- Port uji: 8788 (dasar), 8789 (listener), 8790 (bayar, baru). Jangan pakai 8791 (produksi) atau 8795 (pratinjau).
- Jangan menyentuh `C:\MY FOLDER\QRIS-TRACKING\data`. `DATABASE_URL` dan `TEST_DATABASE_URL` tidak pernah dicetak atau di-commit.
- Semua teks (kode, komentar, dokumen, pesan commit) tanpa tanda pisah panjang (em dash). Pesan commit tanpa baris atribusi atau Co-Authored-By.
- Kerjakan di cabang `migrasi/fase-2`, worktree `C:\MY FOLDER\QRIS-TRACKING\wt-nextjs-fase-2`. Push dan PR hanya setelah pemilik setuju.

## Keputusan fase 2

1. **Notifikasi dan percobaan pertama webhook pindah ke fase 4.** Keduanya mengirim HTTP keluar ke URL milik merchant, dan pelindung SSRF (`server/webhooks.py:_url_blocked`) baru dipindah di fase 4. Mengirim tanpa pelindung itu adalah kemunduran keamanan. Fase 2 tetap mengantrekan `webhook_deliveries` persis seperti Python; Next.js belum melayani produksi sampai fase 6, jadi tidak ada fungsi yang hilang. Spec diperbarui di Task 9.
2. **Pembatas laju pairing di memori proses** (`Map`), sama dengan `_rate_hits` Python, sampai fase 3 memindahkan semua state laju ke Postgres. Komentar `shortcut:` di kodenya.
3. **IP klien = entri pertama `X-Forwarded-For` bila IP sah, selain itu `"unknown"`.** Next.js standalone mengisi header itu dengan alamat soket hanya bila klien tidak mengirimnya (`??=` di `next/dist/server/base-server.js`), dan Vercel menimpanya dengan IP klien asli. Python memercayai header hanya dari peer loopback; di Next.js peer tidak terlihat oleh route handler.
4. **Perbedaan yang diterima** (masukan yang tidak pernah dikirim APK; dicatat di komentar `shortcut:`): literal JSON `NaN`/`Infinity` (Python menerima, Next.js `invalid_json`); JSON bersarang lebih dari sekitar 990 tingkat (Python `RecursionError` menjadi `invalid_json`); urutan kunci objek yang mirip angka di `str(dict)`; pola kustom yang memakai `\W`/`\S` di dalam kelas karakter, `\N{...}`, flag inline selain `(?i)` di awal, atau grup atomik/possessive (Next.js melewati pola itu, Python memakainya).

## Review Focus

1. APK mengirim ulang batch yang sama saat kiriman pertama masih diproses: keduanya 200 dengan outcome sama, tepat satu `payment.paid` (Task 5, `event ganda bersamaan`).
2. Dua kasir membuat tagihan bernominal sama bersamaan: keduanya 201 dengan kode unik berbeda, tidak pernah 500 (Task 5, `tagihan bersamaan`).
3. Teks berisi emoji di batas panjang (nama HP 100, keterangan 255, teks event 2000): dihitung per code point seperti Python (Task 5, `pair: surrogate dan emoji`, `keterangan 255 emoji diterima`, `teks dipotong 2000 code point`).
4. Pola parser kustom merchant ditulis dengan sintaks Python (`(?P<n>...)`, `\:`): tetap terbaca (Task 3 vektor, Task 5 `pola kustom gaya Python`).
5. Nominal dikirim sebagai string, float bulat, atau bool: diterima atau ditolak sama dengan `int()` Python (Task 5, `check: amount gaya int Python`, `check: amount tidak sah`, `invoices: amount tidak sah`).

## Cara menjalankan suite (dipakai semua task)

Dari `server/`. `TEST_DATABASE_URL` menunjuk cluster uji lokal `.pgtest` (port 5433, trust auth, database `qris_test`) dan hanya diisi di sesi terminal. Bila cluster mati: `Start-Process "C:\Program Files\PostgreSQL\18\bin\pg_ctl.exe" -ArgumentList '-D','"C:\MY FOLDER\QRIS-TRACKING\.pgtest"','-o','"-p 5433"','start' -WorkingDirectory "C:\MY FOLDER\QRIS-TRACKING\.pgtest"`.

```powershell
python test_contract_bayar.py                                   # Python, SQLite
$env:TEST_DATABASE_URL = "<url cluster uji>"; python test_contract_bayar.py   # Python, Postgres
npm --prefix ..\web run build
$env:QT_SERVER_CMD = "node .next/standalone/server.js"; $env:QT_SERVER_CWD = "../web"; python test_contract_bayar.py   # Next.js
Remove-Item Env:QT_SERVER_CMD, Env:QT_SERVER_CWD, Env:TEST_DATABASE_URL
```

Lolos berarti baris terakhir `Semua N pemeriksaan lolos.` Tes unit web: `npm --prefix web test` (dengan `TEST_DATABASE_URL` agar tes bigint ikut jalan) dan `npm --prefix web run typecheck`.

---

### Task 1: Tiga sisa fase 1

**Files:**
- Modify: `server/test_contract_dasar.py`
- Create: `web/lib/body.ts`, `web/lib/body.test.ts`
- Modify: `web/app/healthz/route.ts`, `web/app/v1/listener/[...path]/route.ts`
- Modify: `docs/superpowers/plans/2026-12-19-migrasi-nextjs-fase-1.md` (Task 2 dan Task 3: daftar pemeriksaan), `web/README.md` (total)

**Interfaces:**
- Produces di `web/lib/body.ts`:
  - `BODY_LIMIT = 65_536`
  - `readBody(req: Request, method: string): Promise<Uint8Array>`: dipindah apa adanya dari route listener (port `server/http_app.py:405-414`).

- [ ] **Step 1: Perbaiki dan tambah pemeriksaan dasar.** Pemeriksaan `garis miring akhir` membandingkan kode dan pesan: `err(b) == ("device_unknown", "device_unknown")` (tambah helper `err` seperti di suite listener). Tambah di akhir:

```python
c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=10)
c.putrequest("POST", "/healthz"); c.putheader("Content-Length", "70000"); c.endheaders()
r = c.getresponse(); b = r.read(); c.close()
check("POST /healthz besar 413", r.status == 413 and err(b) == ("body_too_large", "body_too_large"), str((r.status, b)))
```

  Body tidak dikirim sama sekali: kedua server menolak dari header, jadi tidak ada balapan tulis-baca.
- [ ] **Step 2: Jalankan di Python SQLite dan Postgres.** Expected: `Semua 13 pemeriksaan lolos.`
- [ ] **Step 3: Tes unit gagal** `web/lib/body.test.ts`: `Content-Length` `"70000"` melempar `ApiError` 413 `body_too_large`; `"abc"` dan `"-1"` melempar 400 `bad_content_length`; method `GET` mengembalikan `Uint8Array` kosong tanpa membaca header; `"2"` dengan body `"{}"` mengembalikan 2 byte. Buat `Request` dengan `new Request("http://x/", {method: "POST", body, headers})`.
- [ ] **Step 4: Pindahkan `readBody`** ke `web/lib/body.ts`; route listener mengimpornya; `POST` di `app/healthz/route.ts` menjadi `async (req) => { try { await readBody(req, "POST"); return GET(); } catch (e) { return apiErrorResponse(e); } }`. `HEAD` tetap `GET`.
- [ ] **Step 5: Jalankan** `npm --prefix web test`, build, lalu suite dasar terhadap Next.js. Expected: unit lolos; `Semua 13 pemeriksaan lolos.`
- [ ] **Step 6: Perbarui daftar pemeriksaan di rencana fase 1.** Task 2 dan Task 3 di rencana fase 1 menyalin daftar yang sekarang ada di `test_contract_dasar.py` (13) dan `test_contract_listener.py` (31): nama pemeriksaan dan syaratnya satu baris per pemeriksaan, plus catatan `Diperbarui 2026-12-21 agar sama dengan suite.` Angka total di `web/README.md` disesuaikan (dasar 13).
- [ ] **Step 7: Commit.** `git commit -m "test(kontrak): pesan garis miring, 413 healthz, daftar pemeriksaan fase 1"`.

### Task 2: Semantik Python untuk nilai JSON dan vektor dari Python

**Files:**
- Create: `server/test_vektor_web.py`, `web/lib/vektor-python.json` (hasil generator), `web/lib/py.ts`, `web/lib/py.test.ts`
- Modify: `web/lib/body.ts`, `web/lib/body.test.ts`, `web/lib/device-auth.ts` (pakai `pyInt`), `web/lib/device-auth.test.ts` bila ada uji `isIntString`, `scripts/run_suites.py` (mode sqlite), `scripts/test_run_suites.py`

**Interfaces:**
- Produces di `server/test_vektor_web.py`: tanpa argumen, membangun ulang semua bagian vektor di memori dan membandingkan dengan `web/lib/vektor-python.json` (satu `check("vektor <bagian> mutakhir", ...)` per bagian, gaya `check()` suite lain, baris akhir `Semua N pemeriksaan lolos.`); dengan `--tulis` menulis berkas itu (`json.dumps(..., ensure_ascii=True, indent=1)` plus baris baru). Task 3 dan Task 4 menambah bagian.
- Produces di `web/lib/py.ts`:
  - `type PyJson = null | boolean | bigint | number | string | PyJson[] | { [k: string]: PyJson }`: hasil parse JSON gaya Python; bilangan bulat `bigint` (Python `int`), bilangan berpecahan/eksponen `number` (Python `float`).
  - `pyStr(v: PyJson): string`: sama dengan `str(v)` Python (`None`, `True`, repr float, repr string dalam list/dict).
  - `pyTruthy(v: PyJson): boolean`: sama dengan `bool(v)` Python.
  - `pyInt(s: string): bigint | null`: sama dengan `int(s)` Python untuk `str`; `null` bila Python melempar `ValueError`.
  - `ndDigits(s: string): bigint | null`: semua karakter `\p{Nd}` menjadi bilangan (nilai digit = jarak ke awal deret Nd berurutan, modulo 10); selain itu `null`.
  - `cpLen(s: string): number`, `cpSlice(s: string, n: number): string`: panjang dan potongan per code point.
  - `PY_SPACE`: isi kelas karakter spasi `str.isspace()` Python: `\t-\r\x1c-\x20\x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000`.
- Produces di `web/lib/body.ts`: `jsonBody(raw: Uint8Array): { [k: string]: PyJson }`: port `server/http_app.py:420-429`. Dekode UTF-8 fatal dengan `ignoreBOM: true` (BOM membuat JSON gagal seperti Python), body kosong menjadi `"{}"`, `JSON.parse` dengan reviver yang mengubah angka yang `context.source`-nya cocok `^-?\d+$` menjadi `BigInt(context.source)`. Gagal dekode, gagal parse, atau bukan objek (array, null, primitif): `ApiError(400, "invalid_json")`.

- [ ] **Step 1: Tulis generator** `server/test_vektor_web.py` dengan dua bagian:
  - `teks_int`: untuk tiap `s` di daftar, `{"s": s, "hasil": str(int(s))}` atau `"hasil": None` bila `ValueError`. Daftar: `"12"`, `" 12 "`, `"\uff11\uff12"`, `"\u0663"`, `"1_000"`, `"+7"`, `"-3"`, `"1__0"`, `"_1"`, `"1_"`, `""`, `" "`, `"1.0"`, `"1e3"`, `"\u00b2"`, `"0x10"`, `"\u00a012\u2003"`, `"12\x85"`, `"\x1c5\x1f"`, `"\ufeff12"`, `"9" * 4300`, `"9" * 4301`.
  - `nilai_json`: untuk tiap teks JSON `t`, `v = json.loads(t)`, `{"json": t, "str": str(v), "truthy": bool(v)}`. Daftar: `0`, `1`, `-0`, `1.0`, `-0.0`, `1.5`, `1e16`, `1e15`, `1e-5`, `0.0001`, `-1.5e-7`, `123456789012345680`, `12345678901234567890`, `1e400`, `true`, `false`, `null`, `""`, `"a'b"`, `"a\"b'"`, `[]`, `{}`, `[1, "a", null, true, 1.5]`, `{"a": [1, {"b": "x"}]}`, `"\ud800"`, `["\u0000\n\t\u00e9\u200b\ud83d\ude00\\"]`, `["\ud800", "it's"]`.
- [ ] **Step 2: Tulis vektor.** Run: `python test_vektor_web.py --tulis` lalu `python test_vektor_web.py`. Expected: `Semua 2 pemeriksaan lolos.`
- [ ] **Step 3: Tes yang gagal** `web/lib/py.test.ts` membaca `./vektor-python.json` (impor JSON). Untuk tiap entri `teks_int`: `pyInt(s)` sama dengan `hasil` (`null` atau `BigInt(hasil)`). Untuk tiap `nilai_json`: parse dengan `jsonBody(new TextEncoder().encode('{"v":' + json + '}')).v`, lalu `pyStr` sama dengan `str` dan `pyTruthy` sama dengan `truthy`. Tambahan: `cpLen("a😀") === 2`, `cpSlice("😀😀", 1) === "😀"`. Di `body.test.ts`: `jsonBody` untuk `""` menjadi `{}`, `"[1]"`, `"null"`, `"{"`, BOM + `"{}"`, dan byte `0xff` melempar 400 `invalid_json`; `'{"a":1,"b":1.0}'` menghasilkan `a === 1n` dan `b === 1`.
- [ ] **Step 4: Jalankan, pastikan gagal.** Run: `npm --prefix web test`.
- [ ] **Step 5: Implementasikan** `py.ts` dan `jsonBody`. Repr float mengikuti Python: digit dari `x.toExponential()` (digit terpendek yang sama dengan repr Python), notasi biasa bila eksponen di `[-4, 16)` dengan `.0` untuk bilangan bulat, selain itu `d.ddde+XX` dengan eksponen minimal dua digit; `inf`, `-inf`, `nan`, `-0.0`. Repr string: kutip tunggal kecuali string berisi `'` tanpa `"`; escape `\\`, kutip yang dipakai, `\t \n \r`; karakter tak tercetak (`\p{Cc}\p{Cf}\p{Cs}\p{Co}\p{Cn}\p{Zl}\p{Zp}\p{Zs}` kecuali spasi) menjadi `\xNN`, `\uNNNN`, atau `\UNNNNNNNN`. `pyInt`: pola `^[PY_SPACE]*[+-]?\p{Nd}+(?:_\p{Nd}+)*[PY_SPACE]*$` (flag `u`), lebih dari 4300 digit `null`.
- [ ] **Step 6: Ganti `isIntString`** di `device-auth.ts` dan `body.ts` dengan `pyInt(...) !== null`; nilai diambil dari `pyInt`. Hapus `isIntString`.
- [ ] **Step 7: Daftarkan generator.** `scripts/run_suites.py`: `server/test_vektor_web.py` masuk daftar mode `sqlite` setelah `test_unit_db.py`; perbarui `scripts/test_run_suites.py` bila ia mengunci isi daftar itu. Run: `python scripts/test_run_suites.py`.
- [ ] **Step 8: Jalankan** `npm --prefix web test`, `npm --prefix web run typecheck`, `python test_contract_listener.py` terhadap Next.js (setelah build). Expected: semua lolos; listener 31.
- [ ] **Step 9: Commit.** `git commit -m "feat(web): semantik nilai JSON gaya Python dengan vektor dari Python"`.

### Task 3: Regex gaya Python dan parser nominal

**Files:**
- Create: `web/lib/py-regex.ts`, `web/lib/amount-parser.ts`, `web/lib/amount-parser.test.ts`
- Modify: `server/test_vektor_web.py`, `web/lib/vektor-python.json`

**Interfaces:**
- Consumes: `cpSlice`, `ndDigits`, `PY_SPACE` (Task 2).
- Produces:
  - `pyRegex(pattern: string, ignoreCase: boolean): RegExp | null` di `py-regex.ts`: menerjemahkan pola `re` Python (str) ke `RegExp` flag `gu` (plus `i`); `null` bila Python akan menolaknya atau terjemahan tidak didukung (pemanggil memperlakukannya seperti `re.error`).
  - Di `amount-parser.ts`: `PROVIDER_PATTERNS: Record<string, string[]>`, `GENERIC: string[]`, `OUTGOING: string`, `NESTED_QUANT: string`, `STRICT_PROVIDERS: string[]` (salinan string pola Python setelah f-string diekspansi, sintaks Python apa adanya); `toInt(raw: string | null | undefined): number | null`; `patternRisky(p: string): boolean`; `extractAmount(text: string | null, pkg?: string | null, customPatterns?: string[]): number | null` (port `server/amount_parser.py:94-122`).

- [ ] **Step 1: Tambah bagian vektor.**
  - `pola_bawaan`: `{"provider": PROVIDER_PATTERNS, "generik": _GENERIC, "keluar": _OUTGOING.pattern, "bersarang": _NESTED_QUANT.pattern, "ketat": sorted(STRICT_PROVIDERS)}`.
  - `ekstrak`: `{"teks", "pkg", "pola", "hasil": extract_amount(teks, pkg, pola)}`. Masukkan semua kasus `extract_amount` dari `server/test_unit_pure.py:27-45` dan `server/test_e2e.py:794-799`, ditambah: `("Rp\u0665\u0660\u0660\u0660 diterima", "id.dana", [])`, `("Rp５.000 masuk", "com.contoh", [])`, `("éKamu bayar Rp10.001 diterima", "id.dana", [])`, `("Kamu\u00a0bayar Rp10.001", "id.dana", [])`, `("rp 12.000 DITERIMA", "id.dana", [])`, `("😀" * 1999 + " Rp5.000", None, [])`, `("😀" * 1995 + " Rp5.000", None, [])`, `("Dana masuk: 12.345", "com.bca.msb", [r"masuk\:\s(?P<n>[\d.]+)"])`, `("total 7", None, [r"(?i)TOTAL\s(\d+)"])`, `("a{b 99", None, [r"a{b (\d+)"])`, `("x]9", None, [r"x](\d)"])`, `("n=5\n", None, [r"n=(\d)$"])`, `("A\r1", None, [r"A.(\d)"])`, `("ab12", None, [r"\bab(\d+)"])`, `("éab12", None, [r"\bab(\d+)"])`, `("12 x", None, [r"(\d+)\Z"])`, `("v 3", None, [r"v\s{,2}(\d)"])`, `("1x", None, [r"(\d)(?P=n)"])`, `("Rp9", None, [r"[]a](\d)"])`. Jangan memasukkan kasus dari daftar Perbedaan yang diterima (mis. `(?x)`).
- [ ] **Step 2: Tulis vektor.** Run: `python test_vektor_web.py --tulis` lalu `python test_vektor_web.py`. Expected: `Semua 4 pemeriksaan lolos.`
- [ ] **Step 3: Tes yang gagal** `amount-parser.test.ts`: konstanta pola TS sama persis dengan `pola_bawaan` (`ketat` dibandingkan dengan `STRICT_PROVIDERS` yang diurutkan); untuk tiap entri `ekstrak`, `extractAmount(teks, pkg, pola)` sama dengan `hasil`. Plus `toInt(null) === null`, `toInt("1.250.000") === 1250000`, `patternRisky(String.raw\`(\d+)+$\`) === true`, `patternRisky("a".repeat(301)) === true`, `patternRisky(String.raw\`Rp(\d+)\`) === false`.
- [ ] **Step 4: Jalankan, pastikan gagal.**
- [ ] **Step 5: Implementasikan `pyRegex`** dengan pemindai satu lintasan yang tahu sedang di dalam kelas karakter atau tidak:

  | Python | Di luar kelas | Di dalam kelas |
  |---|---|---|
  | `\d` / `\D` | `\p{Nd}` / `\P{Nd}` | `\p{Nd}` / `\P{Nd}` |
  | `\w` / `\W` | `[\p{L}\p{N}_]` / `[^\p{L}\p{N}_]` | `\p{L}\p{N}_` / tidak didukung |
  | `\s` / `\S` | `[PY_SPACE]` / `[^PY_SPACE]` | `PY_SPACE` / tidak didukung |
  | `\b` / `\B` | batas kata dari lookaround atas `[\p{L}\p{N}_]` | `\x08` / galat |
  | `\A` / `\Z` | `(?<![\s\S])` / `(?![\s\S])` | galat |
  | `.` | `[^\n]` | `.` |
  | `$` | `(?=\n?(?![\s\S]))` | `$` |
  | `\` + tanda baca bukan sintaks JS | karakter itu (di-escape bila perlu) | karakter itu |
  | `{` bukan kuantifier sah, `}` tunggal, `]` tunggal | `\{`, `\}`, `\]` | apa adanya |
  | `{,n}` | `{0,n}` | apa adanya |
  | `(?P<n>` / `(?P=n)` | `(?<n>` / `\k<n>` | - |
  | `(?i)` di awal pola | dihapus, flag `i` dipakai | - |
  | `(?#...)` | dihapus | - |
  | `]` tepat setelah `[` atau `[^` | - | `\]` |
  | `\UXXXXXXXX` | `\u{XXXXXXXX}` | sama |

  Hasil dibungkus `try { new RegExp(src, flags) } catch { return null }`.
- [ ] **Step 6: Implementasikan `amount-parser.ts`.** Teks dipotong `cpSlice(text, 2000)`; `toInt` meniru `server/amount_parser.py:53-79` (strip `PY_SPACE`, buang desimal setelah `,` pertama, hapus `.`, `ndDigits`, rentang `1..999_999_999_999_999`); grup dicoba berurutan per kecocokan `matchAll`.
- [ ] **Step 7: Jalankan, pastikan lolos.** Run: `npm --prefix web test` dan `npm --prefix web run typecheck`.
- [ ] **Step 8: Commit.** `git commit -m "feat(web): parser nominal dan regex gaya Python, diuji vektor Python"`.

### Task 4: QRIS dinamis

**Files:**
- Create: `web/lib/qris.ts`, `web/lib/qris.test.ts`
- Modify: `server/test_vektor_web.py`, `web/lib/vektor-python.json`

**Interfaces:**
- Consumes: `pyInt` (Task 2).
- Produces: `crc16(data: Uint8Array): number`, `parseTlv(payload: string): [string, string][]`, `buildTlv(items: [string, string][]): string`, `makeDynamic(staticPayload: string, amount: number): string`, `buildStaticSample(name?: string, city?: string): string` (bawaan `"TOKO TEST"`, `"JAKARTA"`). Port `server/qris.py`; potongan dan panjang per code point; panjang TLV dibaca dengan `pyInt` (negatif atau `null` melempar); non-ASCII saat menghitung CRC melempar (Python `UnicodeEncodeError` adalah `ValueError`).

- [ ] **Step 1: Tambah bagian vektor** `dinamis`: `{"statis", "nominal", "hasil": make_dynamic(statis, nominal) atau None bila ValueError}` untuk: sampel bawaan dengan 12345; `build_static_sample("QRIS TEST")` dengan 40001; sampel `"WARUNG X", "BANDUNG"` dengan 1; hasil dinamis sampel bawaan diolah ulang dengan 777; sampel bawaan + tag `55` dengan 100; nominal 0 dan -5; `build_tlv([("00","02"),("01","11")])`; `"000201"` + `"5402+1"`; `"0002٠1"`; `build_tlv([(t, "TOKO é" if t == "59" else v) for t, v in parse_tlv(build_static_sample()) if t != "63"])` dengan 5 (`build_static_sample` sendiri tidak boleh diberi non-ASCII karena menghitung CRC); `""`; `"00"`. Bagian `sampel`: `{"bawaan": build_static_sample(), "uji": build_static_sample("QRIS TEST")}`.
- [ ] **Step 2: Tulis vektor.** Expected: `Semua 6 pemeriksaan lolos.`
- [ ] **Step 3: Tes yang gagal** `qris.test.ts`: `crc16(new TextEncoder().encode("123456789")) === 0x29b1`; tiap entri `dinamis` sama dengan `hasil` (`null` berarti `makeDynamic` melempar); `buildStaticSample()` dan `buildStaticSample("QRIS TEST")` sama dengan `sampel`; `buildTlv(parseTlv(x)) === x` untuk sampel bawaan.
- [ ] **Step 4: Jalankan, pastikan gagal.**
- [ ] **Step 5: Implementasikan** `web/lib/qris.ts`.
- [ ] **Step 6: Jalankan, pastikan lolos**, plus typecheck.
- [ ] **Step 7: Commit.** `git commit -m "feat(web): QRIS dinamis setara qris.py"`.

### Task 5: Suite kontrak jalur bayar (kebenaran dari Python)

**Files:**
- Create: `server/test_contract_bayar.py`
- Modify: `scripts/run_suites.py` (`_API` dan mode `nextjs`, `TEST_PORTS` tambah 8790), `scripts/test_run_suites.py`

**Interfaces:**
- Consumes: `testdb.cleanup/launch/wait_ready/execute/query` (port 8790, suite `contract_bayar`, berkas `test_contract_bayar.db`), `qris.make_dynamic`, `qris.build_static_sample` dari `server/`.
- Produces: suite yang dijalankan ulang di Task 6 sampai 8. Helper (gaya `test_contract_listener.py`): `req`, `err(b) -> (code, message)`, `signed(path, body, method="POST", device="d_bayar", secret=SECRET)`, `call(method, path, obj_or_raw, device=...)` yang mengirim `json.dumps(obj)` (atau `str` mentah) bertanda tangan dan mengembalikan `(status, body_bytes)`, `pair(obj, xff=None)` tanpa tanda tangan, `raw_413(path)` (`http.client` dengan `Content-Length: 70000` tanpa body, seperti Task 1).

- [ ] **Step 1: Tulis data awal** lewat `testdb.execute` setelah server siap (`now` ms, `SECRET = b"k" * 32`, `HOUR = 3_600_000`):
  - `merchants`: `m_bayar` (`webhook_url='http://127.0.0.1:9/hook'`, `api_key='k_bayar'`) dan `m_lain` (`api_key='k_lain'`, tanpa webhook); email unik, `password_hash='x'`.
  - `qris_accounts` milik `m_bayar`, `provider='dana'`: `qr_a` `'Kasir A'` `build_static_sample("TOKO A")` `created_at=now`; `qr_b` `'Kasir B'` `build_static_sample("TOKO B")` `now+1`; `qr_mati` `'Mati'` `usable=0` `now+2`.
  - `devices`: `d_bayar` (`m_bayar`) dan `d_lain` (`m_lain`), `secret=SECRET`, `last_seen_at=NULL`, `online_state=0`, `revoked=0`.
  - `pair_codes` (`code, merchant_id, expires_at, used_by`) milik `m_bayar`: `KODESAH1`, `KODEDUA1`, `KODETIGA`, `KODEEMPT` (`now + 15 menit`, `NULL`); `KODELAMA` (`now - 1000`); `KODEPAKAI` (`used_by='d_lama'`).
  - `invoices` milik `m_bayar` (kolom `id, merchant_id, qris_id, amount, unique_code, payable, description, reference_id, livemode, status, created_at, expires_at`): `inv_paid` (`qr_a`, 10000, 1, 10001, `'Kopi'`, `''`, 1, `pending`, now, now + 15 menit); `inv_late` (20005, `expired`, expires now - 10 menit); `inv_lama` (30007, `expired`, expires now - 2 jam); `inv_custom` (12345, `pending`); `inv_ujimode` (40001, `livemode=0`, `pending`, `created_at = now + HOUR`); `inv_tunda` (`m_bayar`, 50500, `pending`) untuk event bersamaan.
  - `parser_templates`: `(m_bayar, 'com.bca.msb', r'masuk\:\s(?P<n>[\d.]+)', now)`.

- [ ] **Step 2: Tulis pemeriksaan, berurutan per bagian.** Setiap pemeriksaan satu `check`; galat dibandingkan dengan `err(b) == (code, message)` dan `message == code` kecuali disebut lain.

  **A. Pair** (`PAIR = "/v1/listener/pair"`; tanpa `X-Forwarded-For` kecuali A19 sampai A22; total POST pair tanpa XFF di bawah 20):
  - `pair sah 200`: `{"code":"KODESAH1","name":"HP Kasir","appVersion":"0.3.0","deviceHash":"abc"}`: 200, kunci `{"deviceId","deviceSecret","config"}`, `deviceId` cocok `[0-9a-f]{32}`, `deviceSecret` tanpa `=` dan `urlsafe_b64decode(secret + "==")` 32 byte.
  - `pair: config`: `config["qris"] == [{"id":"qr_a","label":"Kasir A","provider":"dana"}, qr_b, qr_mati]`, `[q["usable"] for q in config["accountQris"]] == [True, True, False]`, `len(config["packages"]) == 10`, `config["heartbeatSeconds"] == 180`.
  - `pair: baris perangkat`: `merchant_id='m_bayar'`, `name='HP Kasir'`, `app_version='0.3.0'`, `device_hash='abc'`, `online_state == 1`, `bytes(secret)` sama dengan rahasia hasil dekode.
  - `pair: kode ditandai terpakai`: `pair_codes.used_by == deviceId`.
  - `pair: device.online HP baru`: tepat satu `api_events` `device.online` dengan `data.device.id == deviceId`.
  - `pair: rahasia dipakai heartbeat`: heartbeat `{"battery":90}` bertanda tangan perangkat baru: 200.
  - `pair: kode terpakai`, `pair: kode kedaluwarsa` (`KODELAMA`), `pair: kode milik perangkat lain` (`KODEPAKAI`), `pair: kode bukan string` (`{"code":123}`), `pair: kode surrogate` (`{"code":"ABC\ud800"}`), `pair: body kosong` (body `""`): masing-masing 400 `pair_code_invalid`.
  - `pair: metadata dipotong`: `KODEDUA1` dengan `"N"*500`, `"V"*500`, `"H"*500`: 200; baris `name == "N"*100`, `app_version == "V"*32`, `device_hash == "H"*128`.
  - `pair: nilai bawaan`: `KODETIGA` dengan `{"name": "", "appVersion": 5, "deviceHash": ["x"]}`: 200; `name == "Perangkat"`, `app_version is None`, `device_hash is None`.
  - `pair: surrogate dan emoji`: `KODEEMPT` dengan `{"name": "\ud800" + "😀"*150}`: 200; `name == "\ufffd" + "😀"*99`.
  - `pair: JSON rusak` (`"{"`) dan `pair: JSON bukan objek` (`"[1]"`): 400 `invalid_json`.
  - `pair: GET butuh tanda tangan`: `GET /v1/listener/pair` tanpa header: 401 `device_unknown`.
  - `pair: batas per IP 429`: 21 POST `{"code":"SALAH123"}` dengan `X-Forwarded-For: 203.0.113.10`: 20 pertama 400, ke-21 429 `err == ("rate_limited", "Terlalu banyak percobaan pairing.")`.
  - `pair: IP lain tidak terblokir` (`203.0.113.11`): 400.
  - `pair: XFF multi-entri memakai entri pertama` (`203.0.113.10, 10.0.0.1`): 429.
  - `pair: XFF tidak sah tidak memakai bucket itu` (`bukan-ip`): 400.

  **B. Events** (`EV = "/v1/listener/events"`, perangkat `d_bayar`, `call("POST", EV, {"events": [...]})`):
  - `event DANA masuk -> paid`: `{"id":"ev-dana-1","pkg":"id.dana","title":"Pembayaran Masuk","text":"Rp10.001 diterima di Gorengan Leon.","postedAt": now}`: 200, `results == [{"id":"ev-dana-1","outcome":"paid","amount":10001}]`.
  - `invoice lunas oleh event`: `inv_paid.status == 'paid'`, `paid_event_id == 'm_bayar:ev-dana-1'`, `paid_at` terisi.
  - `baris event`: id `m_bayar:ev-dana-1`: `device_id='d_bayar'`, `pkg='id.dana'`, `big_text is None`, `group_summary == 0`, `posted_at == now`, `amount == 10001`, `outcome == 'paid'`, `invoice_id == 'inv_paid'`.
  - `payment.paid tercatat`: satu `api_events` `payment.paid` dengan `data.invoice.id == 'inv_paid'`, `data.invoice.status == 'paid'`, `livemode is True`.
  - `webhook payment.paid diantrekan`: satu `webhook_deliveries` `event_type='payment.paid'`, `invoice_id='inv_paid'`, `url='http://127.0.0.1:9/hook'`.
  - `event ganda: hasil tersimpan`: kirim ulang batch sama: hasil sama, `payment.paid` untuk `inv_paid` tetap satu.
  - `DANA uang keluar invalid` (`"Kamu bayar Rp10.001 ke Toko"`) dan `DANA tanpa kata masuk invalid` (`"Promo Rp10.001"`): `outcome == "invalid"`, `amount is None`.
  - `paket lain ignored dengan nominal`: `pkg` `com.contoh.lain`, `"Rp5.000 masuk"`: `("ignored", 5000)`.
  - `tanpa tagihan -> unmatched`: `id.dana`, `"Anda menerima Rp77.777"`, id `ev-unmatched`: `("unmatched", 77777)`; satu `payment.unmatched` dengan `data == {"amount": 77777, "pkg": "id.dana", "event_id": "m_bayar:ev-unmatched"}`.
  - `pembayaran telat -> paid_late` (`"Rp20.005 diterima"`; `inv_late` menjadi `paid`), `lewat masa tenggang -> unmatched` (`"Rp30.007 diterima"`; `inv_lama` tetap `expired`), `tagihan mode uji tidak dicocokkan` (`"Rp40.001 diterima"`: `unmatched`).
  - `pola kustom gaya Python`: `pkg` `com.bca.msb`, `"Dana masuk: 12.345 dari pelanggan"`: `("paid", 12345)`, `inv_custom` lunas.
  - `id angka dipertahankan`: `{"id": 12345, "pkg":"com.contoh.lain","text":"halo"}`: hasil `id == "12345"`; baris `m_bayar:12345` ada.
  - `id tidak aman diganti uuid`: `{"id":"a/b c", ..., "text":"penanda-b16"}`: hasil `id == "a/b c"`; id baris dengan `text='penanda-b16'` cocok `m_bayar:[0-9a-f]{32}`.
  - `id kosong menjadi uuid`: tanpa `id`: hasil `id` cocok `[0-9a-f]{32}`.
  - `nilai bukan string dan surrogate`: `{"id":"ev-campur","pkg":"com.contoh.lain","title":7,"text":"x\ud800y","lines":["a","b"],"groupSummary":1,"postedAt":10**30}`: baris `title == "7"`, `text == "x\ufffdy"`, `lines == "['a', 'b']"`, `group_summary == 1`, `posted_at is None`.
  - `postedAt tidak wajar disimpan NULL`: satu batch `ev-pecahan` (`1.5`), `ev-bool` (`True`), `ev-negatif` (`-1`): ketiga `posted_at is None`.
  - `teks dipotong 2000 code point`: `text = "😀"*2500`: baris `text == "😀"*2000`.
  - `pkg surrogate ignored`: `pkg` `"com.contoh\ud800"`: `ignored`; baris `pkg == "com.contoh\ufffd"`.
  - `events kosong`: `{}` dan `{"events": None}`: 200 `{"results": []}`.
  - `events bukan list` (`{"events": {"a": 1}}`) dan `anggota bukan objek` (`{"events": [1]}`): 400 `events_invalid`.
  - `lebih dari 50 event` (51 objek kosong) dan `body lebih dari 49152 byte` (`[{"text": "x"*50000}]`): 413 `batch_too_large`.
  - `body lebih dari 64 KB`: `raw_413(EV)`: 413 `body_too_large`.
  - `JSON rusak`: raw `"{"` bertanda tangan: 400 `invalid_json`.
  - `event ganda bersamaan`: dua thread (`threading.Barrier(2)`) mengirim batch identik `{"id":"ev-tunda","pkg":"id.dana","text":"Rp50.500 diterima"}` dengan tanda tangan berbeda (`ts` sama, body berbeda satu spasi agar tidak replay): keduanya 200, kedua outcome `paid`, tepat satu `payment.paid` untuk `inv_tunda`.

  **C. Check** (`CK = "/v1/listener/check"`):
  - `check menemukan pembayaran`: `{"amount": 10001}`: `found is True`, `payment["id"] == "inv_paid"`, `payment["status"] == "paid"`, `events[0] == {"id":"m_bayar:ev-dana-1","pkg":"id.dana","amount":10001,"outcome":"paid","postedAt": now}`.
  - `check: bentuk payment`: kunci `payment` tepat `{"id","amount","uniqueCode","payable","description","referenceId","livemode","status","createdAt","expiresAt","paidAt","qrString","qrisLabel"}`, `qrisLabel == "Kasir A"`, `qrString == make_dynamic(build_static_sample("TOKO A"), 10001)`, `referenceId == ""`.
  - `check: event tanpa tagihan`: `{"amount": 77777}`: `found is True`, `payment is None`, `events[0]["outcome"] == "unmatched"`.
  - `check: tidak ada`: `{"amount": 1}`: `found is False`, `events == []`, `payment is None`.
  - `check: amount string dan float bulat`: `"10001"` dan `10001.0`: keduanya `found is True`.
  - `check: amount kosong`: `{}`: 200, `found is False`.
  - `check: amount gaya int Python`: `" 12 "`, `"\uff11\uff12"`, `"1_0"`, `"+7"`: semua 200.
  - `check: amount tidak sah`: `True`, `1.5`, `"abc"`, `-1`, `10**30`, `[1]`, `{"a": 1}`, `"1.0"`: semua 400 `amount_invalid`.

  **D. Tagihan listener** (`INV = "/v1/listener/invoices"`):
  - `buat tagihan 201`: `{"amount": 50000, "description": "Nasi"}`: 201; `payment` berisi `amount 50000`, `uniqueCode 1`, `payable 50001`, `status "pending"`, `livemode True`, `referenceId ""`, `description "Nasi"`, `qrisLabel "Kasir A"`, `qrString == make_dynamic(build_static_sample("TOKO A"), 50001)`, `expiresAt - createdAt == 900000`, `paidAt is None`.
  - `kode unik berikutnya`: sekali lagi 50000: `uniqueCode 2`.
  - `kode unik melewati kelipatan 100`: isi 99 tagihan `pending` `payable` 60001..60099 (satu `INSERT` multi-baris, `created_at = now - HOUR`): buat 60000: `uniqueCode 101`.
  - `masa tenggang tidak dipakai ulang`: isi `expired` `payable` 70001 (`expires_at = now - 10 menit`) dan 70002 (`expires_at = now - 2 jam`): buat 70000: `uniqueCode 2`.
  - `qrisId tertentu`: `{"amount":1000,"qrisId":"qr_b"}`: `qrisLabel "Kasir B"`.
  - `qrisId tidak sah`: `"qr_x"`, `"qr_mati"`, `5`: semua 400 `qris_not_found`.
  - `qrisId kosong memakai bawaan`: `""`: 201 `qrisLabel "Kasir A"`.
  - `round robin bergantian`: `UPDATE merchants SET qris_strategy='round_robin', last_qris_id=NULL WHERE id='m_bayar'`; tiga kali `{"amount": 2000}`: label `["Kasir A","Kasir B","Kasir A"]`; `last_qris_id == 'qr_a'`.
  - `invoices: amount tidak sah`: `{}`, `0`, `-5`, `True`, `1.5`, `"abc"`, `None`, `[1]`, `10**30`: semua 400 `amount_invalid`.
  - `invoices: amount string dan float bulat`: `"5000"` dan `5000.0`: 201, `amount 5000`.
  - `keterangan tidak sah`: `5`, `"x"*256`, `"a\ud800"`: semua 400 `description_invalid`.
  - `keterangan None menjadi kosong`: 201 `description ""`.
  - `keterangan 255 emoji diterima`: `"😀"*255`: 201, `description` sama persis.
  - `invoices: JSON rusak`: 400 `invalid_json`.
  - `tanpa QRIS: qrString kosong`: perangkat `d_lain`: 201 `qrString ""`, `qrisLabel ""`.
  - `tagihan bersamaan`: dua thread `{"amount": 90000}` bersamaan: keduanya 201, `uniqueCode` `{1, 2}`.
  - `daftar tagihan`: isi `inv_kedaluwarsa` (`pending`, `expires_at = now - 1000`, `created_at = now + HOUR + 1`); `GET INV`: 200, `len(payments) == 50`, `createdAt` tidak naik, entri `inv_kedaluwarsa` berstatus `expired`.
  - `kedaluwarsa tercatat`: satu `payment.expired` untuk `inv_kedaluwarsa`; baris DB `expired`.
  - `mode uji: qrString sintetis`: entri `inv_ujimode`: `livemode False`, `qrisLabel "QRIS TEST"`, `qrString == make_dynamic(build_static_sample("QRIS TEST"), 40001)`.
  - `HEAD daftar tagihan`: `HEAD INV` bertanda tangan dengan method `GET` di string kanonik: 200, body kosong.

  **E. Tandai lunas** (`MP = lambda i: f"/v1/listener/invoices/{i}/mark-paid"`; isi `inv_manual` `pending` 80001, `inv_batal` `cancelled`, `inv_exp` `expired` (`expires_at = now - 10 menit`), `inv_orang` milik `m_lain` `pending`):
  - `tandai lunas 200`: `POST MP("inv_manual")` body `""`: 200 `{"ok": True}`; baris `paid`, `paid_event_id is None`, `paid_at` terisi.
  - `payment.paid dari tandai lunas`: satu untuk `inv_manual`.
  - `tandai lunas ulang`, `tagihan dibatalkan`, `milik merchant lain` (status tetap `pending`), `path tanpa id` (`POST /v1/listener/invoices/mark-paid`): semua 404 `invoice_not_found`.
  - `tagihan kedaluwarsa diterima`: `inv_exp`: 200, baris `paid`.
  - `GET tandai lunas`: `GET MP("inv_manual")` bertanda tangan: 404 `not_found`.

- [ ] **Step 3: Jalankan di Python SQLite dan Postgres.** Expected keduanya `Semua N pemeriksaan lolos.` dengan N yang sama. Aturan Global Constraints berlaku bila ada yang gagal; catat perubahan pemeriksaan di pesan commit.
- [ ] **Step 4: Daftarkan suite**: `server/test_contract_bayar.py` setelah `test_contract_listener.py` di `_API` dan di mode `nextjs`; `TEST_PORTS` tambah 8790; `scripts/test_run_suites.py` disesuaikan. Run: `python scripts/test_run_suites.py`.
- [ ] **Step 5: Commit.** `git commit -m "test(kontrak): suite jalur bayar HP dari server Python"`.

### Task 6: Pembatas laju, pair, dan dispatcher listener

**Files:**
- Create: `web/lib/rate-limit.ts`, `web/lib/rate-limit.test.ts`, `web/lib/listener.ts`
- Modify: `web/app/v1/listener/[...path]/route.ts`, `web/vitest.config.ts`

**Interfaces:**
- Consumes: `readBody`, `jsonBody` (Task 1, 2), `withDb`, `nowMs`, `authDevice`, `merchantConfig`, `refreshDeviceStates`, `apiErrorResponse`, `json`.
- Produces:
  - `hitRateLimit(key: string, limit: number, windowS: number, now?: number): boolean` (`now` bawaan `Date.now()`, ms): mencatat hit lalu `true` bila hit dalam jendela melebihi `limit` (port `server/http_app.py:724-732`; sapuan kunci basi paling sering sekali per 60 detik seperti `_sweep_rate_state`). Komentar `shortcut: state di memori per instance, pindah ke tabel Postgres di fase 3`.
  - `rateHits: Map<string, number[]>` (diekspor untuk tes).
  - `clientIp(headers: Headers): string`: entri pertama `X-Forwarded-For` yang sah menurut `net.isIP`, selain itu `"unknown"` (Keputusan 3).
  - `handleListener(req: Request, method: "GET" | "POST"): Promise<Response>` di `web/lib/listener.ts`; route hanya mengekspor `GET`, `HEAD = GET`, `POST`, dan `unsupported`.

- [ ] **Step 1: Tes yang gagal** `rate-limit.test.ts`: 20 hit `false`, hit ke-21 `true`; hit pada `now + 300_001` untuk kunci yang sama `false`; kunci yang semua hit-nya basi hilang dari `rateHits` setelah hit kunci lain 60 detik kemudian; `clientIp` untuk `"203.0.113.10, 10.0.0.1"` adalah `"203.0.113.10"`, untuk `"bukan-ip"` dan tanpa header `"unknown"`.
- [ ] **Step 2: Jalankan, pastikan gagal.**
- [ ] **Step 3: Implementasikan `rate-limit.ts`.**
- [ ] **Step 4: Pindahkan dispatcher ke `listener.ts` dan tambah pair** sesuai `server/http_app.py:723-789`: kunci laju `pair:<clientIp>`, batas 20 per 300 detik, pesan `Terlalu banyak percobaan pairing.`; validasi kode (`string` dan `isWellFormed()`); satu `withDb` untuk SELECT kode, klaim `UPDATE ... used_by IS NULL AND expires_at>=now` (jumlah baris bukan 1 menjadi 400), dan `INSERT devices` (`last_seen_at = paired_at = now`); lalu `withDb(refreshDeviceStates)`; lalu `withDb(merchantConfig)`. Nama: `string` tidak kosong, `toWellFormed()`, `cpSlice` 100, selain itu `"Perangkat"`; `deviceHash` 128 dan `appVersion` 32 dengan aturan yang sama, bukan `string` menjadi `NULL`. Rahasia `randomBytes(32)`, dijawab `toString("base64url")`. Heartbeat tetap sama.
- [ ] **Step 5: `vitest.config.ts`**: `lib/listener.ts` dan `lib/services/**` dikecualikan dari cakupan (dijaga suite kontrak); `lib/rate-limit.ts`, `lib/py.ts`, `lib/body.ts`, `lib/qris.ts` memakai ambang `penuh`.
- [ ] **Step 6: Jalankan** `npm --prefix web test` dengan cakupan (`npm --prefix web run test:coverage`), typecheck, build, lalu `test_contract_listener.py`, `test_contract_dasar.py`, dan `test_contract_bayar.py` terhadap Next.js. Expected: unit dan cakupan lolos; listener 31, dasar 13; bayar lolos seluruh bagian A, gagal pertama di bagian B.
- [ ] **Step 7: Commit.** `git commit -m "feat(web): pairing HP dengan pembatas laju per IP"`.

### Task 7: Event pembayaran dan check

**Files:**
- Create: `web/lib/services/invoices.ts`, `web/lib/services/payments.ts`
- Modify: `web/lib/listener.ts`, `web/lib/services/events.ts` (komentar shortcut)

**Interfaces:**
- Consumes: `extractAmount` (Task 3), `makeDynamic`, `buildStaticSample` (Task 4), `pyStr`, `pyTruthy`, `cpSlice`, `PyJson` (Task 2), `merchantPackages`, `recordEvent`, `DeviceRow`.
- Produces:
  - Di `invoices.ts`: `MAX_AMOUNT = 999_999_999_999_999`, `INVOICE_TTL_S = 900`, `PAID_LATE_GRACE_S = 3600`, `TEST_STATIC_PAYLOAD = buildStaticSample("QRIS TEST")`, `type InvoiceRow`, `type InvoiceJson`, `invoiceJson(tx: Tx, row: InvoiceRow): Promise<InvoiceJson>` (port `server/services.py:110-137`; `makeDynamic` gagal menjadi `""`).
  - Di `payments.ts`: `processEvent(device: DeviceRow, ev: { [k: string]: PyJson }): Promise<{ id: string; outcome: string; amount: number | null }>` (port `server/services.py:442-573`).
  - `amountArg(v: PyJson | undefined): bigint` di `listener.ts` (tidak diekspor): `boolean` atau float tak bulat melempar 400 `amount_invalid`; nilai falsy Python menjadi `0n`; `bigint` apa adanya; float bulat `BigInt(v)`; `string` lewat `pyInt` (null melempar); selain itu melempar. Sama dengan `server/http_app.py:820-829` dan `857-864`.

- [ ] **Step 1: Implementasikan `invoiceJson`.**
- [ ] **Step 2: Implementasikan `processEvent`.** Satu `withDb`: `SELECT pg_advisory_xact_lock(hashtextextended(${merchantId}, 0))`; `clientId = pyStr(pyTruthy(ev.id) ? ev.id : <uuid hex>)`; id simpan `<merchant>:<clientId>` bila cocok `^[A-Za-z0-9._-]{1,128}$`, selain itu `<merchant>:<uuid hex>`; event yang sudah ada dikembalikan apa adanya; `pkg = pyStr(truthy ? ev.pkg : "").toWellFormed()`; teks gabungan `title text bigText subText lines` dengan aturan yang sama dipisah spasi; pola kustom dari `parser_templates`; `matchInvoice` (port `server/services.py:549-573`, `ORDER BY (status='expired'), created_at`); `postedAt` hanya `bigint` dalam `0..now+7 hari`; kolom teks lewat `_str_or_none` (`null` tetap `NULL`, lainnya `pyStr`, `toWellFormed`, `cpSlice` 2000), `pkg` `cpSlice` 128; `group_summary` dari `pyTruthy`. Pelanggaran kunci `23505` saat INSERT: `withDb` baru membaca hasil tersimpan, tidak ada lagi dilempar ulang. Sesudah commit, `withDb` terpisah untuk `recordEvent` `payment.paid` (data `{invoice}`) atau `payment.unmatched` (data `{amount, pkg, event_id}`).
- [ ] **Step 3: Cabang `events` dan `check`** di `handleListener` sesuai `server/http_app.py:798-853`: `events` falsy menjadi `[]`; bukan array atau anggota bukan objek polos 400 `events_invalid`; lebih dari 50 atau `raw.length > 49_152` 413 `batch_too_large`; event diproses berurutan. `check`: `amountArg`, rentang `0..MAX_AMOUNT`, event 30 hari terakhir `ORDER BY received_at DESC LIMIT 20`, `payment` dari event pertama yang punya tagihan.
- [ ] **Step 4: Ganti komentar** di `recordEvent` menjadi `// shortcut: notifikasi dan percobaan pertama webhook belum dikirim; menyusul di fase 4 bersama pelindung SSRF`.
- [ ] **Step 5: Jalankan** typecheck, `test:coverage`, build, lalu `test_contract_bayar.py` dan `test_contract_listener.py` terhadap Next.js. Expected: bayar lolos bagian A sampai C, gagal pertama di bagian D; listener 31.
- [ ] **Step 6: Commit.** `git commit -m "feat(web): event pembayaran HP, pencocokan tagihan, dan check"`.

### Task 8: Tagihan listener dan tandai lunas

**Files:**
- Modify: `web/lib/services/invoices.ts`, `web/lib/listener.ts`

**Interfaces:**
- Consumes: `invoiceJson`, `recordEvent`, `amountArg`, `cpLen`.
- Produces di `invoices.ts`:
  - `createInvoice(merchantId: string, amount: bigint, description: PyJson | undefined, qrisId: PyJson | undefined): Promise<InvoiceJson>`: port `server/services.py:298-409` untuk jalur listener (`reference_id = ""`, `livemode = true`, tanpa `expires_minutes`, `require_detection`, `expected_nmid`, `allowed_qris_ids`). Galat `ApiError(400, <kode>)` dengan kode Python.
  - `expireInvoices(merchantId: string): Promise<void>`: `UPDATE ... RETURNING id`, lalu satu `withDb` per tagihan untuk `recordEvent` `payment.expired`.
  - `markInvoicePaid(merchantId: string, invoiceId: string): Promise<boolean>`: `paid_event_id = NULL`, status `pending` atau `expired`, lalu `withDb` terpisah untuk `payment.paid`.

- [ ] **Step 1: Implementasikan `createInvoice`.** Validasi berurutan seperti Python: nominal (`<= 0` atau `> MAX_AMOUNT`), keterangan (`null`/tidak ada menjadi `""`; bukan `string`, lebih dari 255 code point, atau tidak `isWellFormed` menjadi `description_invalid`), `qrisId` (`null`/tidak ada boleh; bukan `string` atau tidak `isWellFormed` menjadi `qris_not_found`). Pemilihan QRIS dan round robin di transaksi percobaan pertama; tiap percobaan (maksimal 100) satu `withDb`: baca payable terpakai (`pending`, atau `expired` dengan `expires_at >= now - 3600 detik`), kode unik pertama `1..999` yang bukan kelipatan 100, INSERT. Pelanggaran `23505` memulai percobaan baru tanpa `UPDATE last_qris_id` (sama dengan `c.rollback()` Python yang ikut membatalkan pembaruan itu). Habis: `unique_code_exhausted`. Hasil dibaca di `withDb` baru lalu `invoiceJson`.
- [ ] **Step 2: Implementasikan `expireInvoices` dan `markInvoicePaid`.**
- [ ] **Step 3: Cabang `invoices` GET/POST dan `mark-paid`** sesuai `server/http_app.py:855-886`: POST 201 `{payment}`; GET menjalankan `expireInvoices` lalu 50 terbaru `ORDER BY created_at DESC` sebagai `{payments}`; `mark-paid` hanya POST, id dari `path.split("/")[4]`, gagal 404 `invoice_not_found`, berhasil `{"ok": true}`.
- [ ] **Step 4: Jalankan** typecheck, `test:coverage`, build, lalu ketiga suite kontrak terhadap Next.js. Expected: dasar 13, listener 31, bayar `Semua N pemeriksaan lolos.` dengan N sama dengan Task 5.
- [ ] **Step 5: Commit.** `git commit -m "feat(web): tagihan listener dan tandai lunas setara Python"`.

### Task 9: Dokumen dan verifikasi akhir

**Files:**
- Modify: `web/README.md`, `docs/superpowers/specs/2026-12-19-migrasi-nextjs-design.md` (tabel fase)

- [ ] **Step 1: `web/README.md`**: isi fase 2 (endpoint listener yang sudah pindah, Keputusan fase 2 nomor 1 sampai 3 secara singkat), suite `test_contract_bayar.py` di port 8790, generator `server/test_vektor_web.py` (`--tulis` setelah mengubah kasus atau kode Python yang divektorkan), total pemeriksaan terbaru.
- [ ] **Step 2: Spec**: baris fase 2 tabel menjadi "pair, events (parser DANA ketat), check, tagihan listener, tandai lunas, `record_event` dan antre webhook" dengan pagar "`test_contract_bayar.py` lolos di Python SQLite, Python Postgres, dan Next.js"; "percobaan pertama webhook dan notifikasi di `after()`" pindah ke baris fase 4 dengan alasan satu kalimat (dikirim bersama pelindung SSRF).
- [ ] **Step 3: Verifikasi penuh.** Semua harus lolos:
  - `npm --prefix web run typecheck`, `npm --prefix web run test:coverage` dengan `TEST_DATABASE_URL`, `npm --prefix web run build`
  - `python scripts/run_suites.py --mode sqlite`
  - `python scripts/run_suites.py --mode postgres --only test_contract_dasar.py --only test_contract_listener.py --only test_contract_bayar.py --only test_e2e.py --only test_api_v2.py --only test_superior.py` (`test_db_compat.py` dilewati di lokal karena memakai port 8795)
  - `python scripts/run_suites.py --mode nextjs`
  - `test_parity.py`: hanya kegagalan lama `SDK Node bekerja` yang boleh muncul
- [ ] **Step 4: Cek tanda pisah panjang.** Run: `python scripts/check_em_dash.py main`. Expected: lolos.
- [ ] **Step 5: Commit.** `git commit -m "docs(web): fase 2 jalur bayar HP dan pagar kontraknya"`.
