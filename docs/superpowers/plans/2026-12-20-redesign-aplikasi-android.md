# Redesign Aplikasi Android QRISTrack Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tampilan aplikasi Android QRISTrack disamakan dengan dashboard web (netral, aksen hijau, sudut 14 px) dan satu layar panjang dipecah menjadi tiga tab (Status, Cek nominal, Pengaturan), tanpa mengubah perilaku pairing, pengiriman notifikasi, dan keamanan.

**Architecture:** `MainActivity.kt` (1.206 baris) dipecah ke paket `id.qrislistener.app.ui` per layar. Logika tampilan yang bisa diuji (status utama, kemajuan izin, host server, validasi pairing, format nominal, hasil cek, navigasi) menjadi fungsi Kotlin murni dengan tes JVM di `src/test`. Navigasi tab dan sub-layar memakai state Compose biasa ditambah `BackHandler`, tanpa pustaka navigasi. Kerangka memakai `Scaffold` dan `NavigationBar` Material3 supaya aman untuk edge-to-edge (targetSdk 35 memaksanya di Android 15 ke atas).

**Tech Stack:** Kotlin, Jetpack Compose Material3 (versi BOM dari PR #27), JUnit 4, Gradle (`./gradlew testDebugUnitTest lintDebug assembleDebug`, sama dengan job CI `android`).

**Spec:** Bagian "Spesifikasi desain" di bawah, diambil dari kanvas "Desain aplikasi Android QRISTrack" (artifact pribadi pemilik repo; tautannya ada di percakapan, bukan di repo). Keputusan pemilik pada 2026-12-20: gaya disamakan dengan dashboard; navigasi memakai tab bawah.

## Spesifikasi desain

**Token warna** (nilai sama dengan `:root` di `server/templates.py`):

| Peran | Terang | Gelap |
|---|---|---|
| Latar (`background`) | `#FAFAFA` | `#171717` |
| Permukaan kartu (`surface`) | `#FFFFFF` | `#0A0A0A` |
| Permukaan 2 (pil tab aktif, lingkaran nomor) | `#F0F0F0` | `#262626` |
| Tinta (`onBackground`, `onSurface`) | `#0A0A0A` | `#FAFAFA` |
| Tinta 2 (teks pendukung) | `#737373` | `#A1A1A1` |
| Garis | `#E5E5E5` | `#2A2A2A` |
| Tombol utama (latar / teks) | `#171717` / `#FFFFFF` | `#E5E5E5` / `#171717` |
| Aksen / titik hidup | `#16A34A` | `#4ADE80` |
| Teks OK | `#15803D` | `#4ADE80` |
| Teks peringatan | `#C2410C` | `#FB923C` |
| Teks bahaya | `#B91C1C` | `#FB7185` |
| Latar nada (OK / peringatan / bahaya) | `#F0FDF4` / `#FFF7ED` / `#FEF2F2` | aksen dengan alfa 0,12 |

**Bentuk:** kartu 14 dp, tombol dan kolom 8 dp, garis kartu 1 dp, tanpa bayangan. Tinggi tombol utama 52 dp, tombol lain minimal 48 dp.

**Huruf:** huruf sistem (Roboto). Skala: 12 (label kecil), 14 (isi), 16 (judul baris), 18 (nama aplikasi di header), 22 (judul layar). Judul status memakai huruf biasa, bukan huruf besar semua. Kode pairing memakai `FontFamily.Monospace`.

**Struktur:**
- Belum terhubung: satu layar "Hubungkan HP ini ke server" tanpa tab. Isi: kalimat privasi, tiga langkah bernomor, tombol utama "Pindai QR pairing", pemisah "atau isi manual", kolom Alamat server, Kode pairing, Nama perangkat, baris lipat "Pengaturan lanjutan" (berisi URL penemuan server), tombol garis "Hubungkan".
- Terhubung: header (logo, "QRISTrack", nama perangkat) dan tab bawah Status, Cek nominal, Pengaturan.
  - Status: kartu status (titik nada + judul + kalimat), daftar izin di bawahnya **hanya bila izin belum lengkap**, kartu antrean **hanya bila antrean > 0** (tombol "Kirim sekarang"), daftar "Ringkasan" (Kontak server terakhir, Pembayaran terakhir, Antrean, Server berupa host saja), baris "Izin HP lengkap" bila lengkap (membuka sub-layar Izin HP), tombol garis "Tes koneksi ke server".
  - Cek nominal: kolom nominal besar berawalan "Rp" dengan pemisah ribuan, tombol "Cek pembayaran", kartu hasil berwarna (Ada / Tidak ditemukan / Gagal), petunjuk bahwa notifikasi "Pembayaran belum cocok" mengisi nominal otomatis.
  - Pengaturan: grup Suara (dua sakelar), Pemantauan (Aplikasi merchant, Izin HP), Server (Alamat server, Alamat server otomatis), Perangkat (Nama perangkat, Versi aplikasi), lalu tombol merah "Putuskan perangkat ini" dengan dialog konfirmasi.
  - Sub-layar: Aplikasi merchant (10 kotak centang dari `MerchantApps.ALL`), Izin HP (daftar izin lengkap + "Periksa ulang"), Alamat server otomatis (kolom URL penemuan + "Simpan" dan "Ambil alamat terbaru").

## Global Constraints

- Jangan pernah memakai em dash (U+2014) di kode, teks UI, komentar, commit, atau deskripsi PR. CI menjalankan `scripts/check_em_dash.py` pada baris tambahan. Teks lama yang dipindah dan berisi em dash diganti koma atau titik dua.
- Teks UI berbahasa Indonesia dan memakai kata "dashboard" seperti teks yang sudah ada.
- Perilaku tetap sama: `parsePairInput`, `ApiClient.pair` lalu `Prefs.savePairing`, `WorkScheduler.enqueueSend`, polling status tiap 10 detik, ambang koneksi bermasalah 7 menit (`>`, bukan `>=`), heartbeat, cek nominal, `Discovery.refresh(prefs, force = true)` saat layar dibuka dan saat "Ambil alamat terbaru", unpair (`prefs.wipe()` lalu `WorkScheduler.cancelSend`), periksa ulang izin saat `ON_RESUME`, pemindai ZXing, deep link `qrislistener://pair`, extra `checkAmount`.
- Satu perubahan perilaku yang disengaja: QR atau deep link pairing yang masuk saat HP sudah terhubung langsung dikonsumsi tanpa aksi (dulu mengisi formulir yang tersembunyi).
- Paket dan ID teknis tetap `id.qrislistener.app`. Tidak ada dependensi baru: ikon berupa vector drawable di `res/drawable`, navigasi tanpa pustaka.
- Basis cabang: `main` setelah PR #27 (pembaruan toolchain AGP 9) di-merge. Bila #27 belum masuk, tunggu; jangan menggabungkan isinya ke cabang ini.
- Jangan memasang APK `apk-debug` dari CI ke HP. Kunci tanda tangannya berbeda, pembaruan ditolak, dan uninstall menghapus pairing. Build lokal dengan kunci yang sama lalu `adb install -r`.
- Commit tanpa trailer atribusi AI. Jangan push, buka PR, atau merge tanpa persetujuan pemilik.

## Review Focus

1. Notifikasi "Pembayaran belum cocok" diketuk saat aplikasi sedang di tab lain atau tertutup: aplikasi harus pindah ke tab Cek nominal dengan nominal terisi. Dikunci tes `AppNavTest.incomingCheck_opensCheckTab_fromSubScreen` (Task 2) dan butir uji HP Task 9.
2. Edge-to-edge di Android 15/16: header tidak tertutup status bar, tab bawah tidak tertutup gesture bar, keyboard tidak menutupi kolom nominal dan kolom pairing. Butir uji HP Task 9.
3. Tombol kembali: sub-layar ke tab asalnya, tab Cek atau Pengaturan ke Status, Status keluar aplikasi. Tab dan sub-layar bertahan saat rotasi. Dikunci tes `AppNavTest` (Task 2) dan butir uji HP Task 9.
4. Nama perangkat atau alamat server yang panjang tidak merusak baris (dipotong dengan elipsis). Dikunci tes `StatusLogicTest.serverHost_*` (Task 2) dan butir uji HP Task 9.
5. Mode gelap: teks tinta 2 dan warna nada tetap terbaca. Butir uji HP Task 9.

## Struktur file

| File | Tanggung jawab |
|---|---|
| `android/app/src/main/java/id/qrislistener/app/MainActivity.kt` | Hanya Activity: izin notifikasi, deep link, extra `checkAmount`, pemindai, `enableEdgeToEdge()`, `setContent { QrisTheme { AppRoot(...) } }` |
| `.../app/ui/Format.kt` | `formatTime`, `relativeTime`, `formatRupiah`, `statusLabel`, `friendlyError` (dipindah apa adanya, jadi `internal`) |
| `.../app/ui/theme/Theme.kt` | `QrisTheme`, `QrisTokens` (warna tambahan per mode), `LocalQrisTokens` |
| `.../app/ui/components/Components.kt` | `SectionCard`, `KeyValueRow`, `ToneDot`, `PrimaryButton`, `SecondaryButton`, `SwitchRow`, `NavRow`, `StepBadge`, `AppHeader` |
| `.../app/ui/AppNav.kt` | `Tab`, `SubScreen`, `NavState` dan fungsi navigasi murni, `NavStateSaver` |
| `.../app/ui/AppRoot.kt` | Pilih Pairing atau kerangka tab; `Scaffold` + `NavigationBar`; `BackHandler`; snackbar |
| `.../app/ui/status/StatusLogic.kt` | Murni: `Tone`, `Hero`, `heroFor`, `SetupProgress`, `setupProgress`, `serverHost` |
| `.../app/ui/status/StatusScreen.kt` | Layar Status dan polling 10 detik |
| `.../app/ui/setup/SetupChecklist.kt` | Daftar izin HP (dipakai di Status dan sub-layar Izin HP) |
| `.../app/ui/pairing/PairingLogic.kt` | Murni: `PairField`, `PairProblem`, `pairingProblem` |
| `.../app/ui/pairing/PairingScreen.kt` | Layar Hubungkan, termasuk `parsePairInput` yang dipindah |
| `.../app/ui/check/CheckLogic.kt` | Murni: `groupThousands`, `originalToTransformed`, `transformedToOriginal`, `CheckResult`, `checkResultOf` |
| `.../app/ui/check/CheckScreen.kt` | Layar Cek nominal dan `ThousandsTransformation` |
| `.../app/ui/settings/SettingsScreen.kt` | Layar Pengaturan, dialog putus |
| `.../app/ui/settings/SubScreens.kt` | Sub-layar Aplikasi merchant, Izin HP, Alamat server otomatis |
| `android/app/src/main/res/drawable/ic_logo.xml`, `drawable-night/ic_logo.xml` | Logo QR Klasik dari `branding/logo.svg` dan `branding/logo-dark.svg` |
| `android/app/src/main/res/drawable/ic_tab_status.xml`, `ic_tab_check.xml`, `ic_tab_settings.xml`, `ic_scan.xml`, `ic_chevron_right.xml`, `ic_check.xml`, `ic_alert.xml`, `ic_shield_check.xml`, `ic_send.xml`, `ic_refresh.xml`, `ic_logout.xml`, `ic_info.xml` | Ikon garis 24 dp, `strokeWidth` 2, warna dari `tint` |
| `android/app/src/main/res/values/themes.xml`, `values-night/themes.xml` | `windowBackground` `#FAFAFA` / `#171717` agar tidak berkedip saat dibuka |
| `android/app/src/test/java/id/qrislistener/app/ui/...Test.kt` | Tes JVM untuk semua file `*Logic.kt` dan `AppNav.kt` |

Semua perintah Gradle dijalankan dari folder `android/` (Windows: `.\gradlew.bat`).

---

### Task 1: Pecah MainActivity tanpa mengubah tampilan

**Files:**
- Modify: `android/app/src/main/java/id/qrislistener/app/MainActivity.kt`
- Create: `.../app/ui/Format.kt`, `.../app/ui/LegacyScreens.kt`

**Interfaces:**
- Produces: `internal fun formatTime(ms: Long): String`, `internal fun relativeTime(ms: Long): String`, `internal fun formatRupiah(amount: Long): String`, `internal fun statusLabel(status: String): String`, `internal fun friendlyError(e: Throwable): String` di `id.qrislistener.app.ui`. `QrisTheme`, `AppScreen` dan composable lain pindah ke `LegacyScreens.kt` sebagai `internal`, isi tidak berubah. File ini dihapus di Task 8.

- [ ] **Step 1: Pastikan basis benar.** `git log --oneline -1 origin/main` harus berisi merge PR #27. Buat cabang `feat/redesign-aplikasi-android` dari `origin/main` di worktree baru.
- [ ] **Step 2: Jalankan baseline.** `./gradlew testDebugUnitTest lintDebug assembleDebug`. Expected: BUILD SUCCESSFUL. Bila gagal, berhenti dan laporkan; jangan mulai mengubah kode.
- [ ] **Step 3: Pindahkan kode.** Fungsi format dan `friendlyError` ke `ui/Format.kt`; `QrisTheme`, `okColor`, `warnColor`, `PairInput`, `PAIR_CODE_REGEX`, `parsePairInput`, `AppScreen`, `PairingCard`, `StatusSection`, `StatusRow`, `SwitchRow`, `HealthSection`, `PermissionRow` ke `ui/LegacyScreens.kt`. `MainActivity.kt` hanya berisi class Activity dan import yang perlu.
- [ ] **Step 4: Ganti em dash yang ikut pindah.** Baris yang dipindah dihitung sebagai baris tambahan oleh CI, jadi em dash di teks (`"0 ... semua terkirim"`, `"Akses notifikasi belum aktif ... pembayaran"`, `"ADA ... terkait"`, `"dicabut dari dashboard ... hubungkan ulang"`) dan di komentar diganti koma atau titik dua. Perintah `grep -rn $'\u2014' android/app/src/main/java/id/qrislistener/app/MainActivity.kt android/app/src/main/java/id/qrislistener/app/ui` harus kosong.
- [ ] **Step 5: Verifikasi.** `./gradlew testDebugUnitTest lintDebug assembleDebug`. Expected: BUILD SUCCESSFUL, `lintDebug` tanpa masalah baru di luar `lint-baseline.xml`.
- [ ] **Step 6: Commit.** `git commit -m "refactor(android): pecah MainActivity ke paket ui tanpa ubah tampilan"`

### Task 2: Logika tampilan murni dan tesnya

**Files:**
- Create: `.../app/ui/status/StatusLogic.kt`, `.../app/ui/pairing/PairingLogic.kt`, `.../app/ui/check/CheckLogic.kt`, `.../app/ui/AppNav.kt`
- Test: `android/app/src/test/java/id/qrislistener/app/ui/status/StatusLogicTest.kt`, `.../ui/pairing/PairingLogicTest.kt`, `.../ui/check/CheckLogicTest.kt`, `.../ui/AppNavTest.kt`

**Interfaces:**
- Consumes: `statusLabel(status: String): String` dari Task 1.
- Produces (tanpa import Android atau Compose):
  - `enum class Tone { OK, WARN, BAD }`, `data class Hero(val title: String, val body: String, val tone: Tone)`, `const val STALE_MS = 7 * 60 * 1000L`, `fun heroFor(accessOn: Boolean, clockWrong: Boolean, lastOkAt: Long, now: Long, since: String): Hero`
  - `data class SetupProgress(val done: Int, val total: Int) { val complete: Boolean }`, `fun setupProgress(access: Boolean, battery: Boolean, notif: Boolean): SetupProgress`
  - `fun serverHost(url: String?): String`
  - `enum class PairField { SERVER, CODE }`, `data class PairProblem(val field: PairField, val message: String)`, `fun pairingProblem(finalCode: String, rawCode: String, parsed: Boolean, finalApi: String): PairProblem?`
  - `fun groupThousands(digits: String): String`, `fun originalToTransformed(length: Int, offset: Int): Int`, `fun transformedToOriginal(length: Int, offset: Int): Int`
  - `sealed interface CheckResult { data class Found(val invoiceShort: String?, val statusLabel: String?); data object NotFound; data class Failed(val message: String) }`, `fun checkResultOf(found: Boolean, paymentId: String?, status: String?): CheckResult`
  - `enum class Tab { STATUS, CHECK, SETTINGS }`, `enum class SubScreen { MERCHANT_APPS, PERMISSIONS, DISCOVERY }`, `data class NavState(val tab: Tab = Tab.STATUS, val sub: SubScreen? = null)`, `fun NavState.back(): NavState?` (null berarti keluar), `fun NavState.openTab(t: Tab): NavState`, `fun NavState.open(s: SubScreen): NavState`, `fun NavState.forIncomingCheck(): NavState`

- [ ] **Step 1: Tulis tes yang gagal.** `NOW = 1_800_000_000_000L`.

```kotlin
// StatusLogicTest
@Test fun accessOff_winsOverEverything() {
    val h = heroFor(false, true, 0L, NOW, "")
    assertEquals("Perlu tindakan", h.title); assertEquals(Tone.BAD, h.tone)
    assertTrue(h.body.startsWith("Akses notifikasi belum aktif"))
}
@Test fun clockWrong_isWarn() {
    val h = heroFor(true, true, NOW - 1_000, NOW, "")
    assertEquals("Perlu tindakan", h.title); assertEquals(Tone.WARN, h.tone)
    assertTrue(h.body.startsWith("Jam HP tidak sinkron"))
}
@Test fun neverContacted_isUnproven() =
    assertEquals("Belum terbukti terhubung", heroFor(true, false, 0L, NOW, "").title)
@Test fun staleBeyondSevenMinutes_isConnectionProblem() {
    val h = heroFor(true, false, NOW - STALE_MS - 1, NOW, "8 menit lalu")
    assertEquals("Koneksi bermasalah", h.title); assertTrue("8 menit lalu" in h.body)
}
@Test fun exactlySevenMinutes_isStillListening() =
    assertEquals("Mendengarkan", heroFor(true, false, NOW - STALE_MS, NOW, "").title)
@Test fun fresh_isListening() = assertEquals(Tone.OK, heroFor(true, false, NOW, NOW, "").tone)
@Test fun setupProgress_counts() {
    assertEquals(SetupProgress(3, 3), setupProgress(true, true, true)); assertTrue(setupProgress(true, true, true).complete)
    assertEquals(SetupProgress(1, 3), setupProgress(false, true, false)); assertFalse(setupProgress(false, true, false).complete)
}
@Test fun serverHost_stripsSchemeAndPath() {
    assertEquals("qris.tokoanda.id", serverHost("https://qris.tokoanda.id"))
    assertEquals("abc.ngrok-free.app", serverHost("https://abc.ngrok-free.app/"))
    assertEquals("x.test:8443", serverHost("https://x.test:8443/api"))
}
@Test fun serverHost_fallsBack() { assertEquals("-", serverHost(null)); assertEquals("bukan url", serverHost("bukan url")) }

// PairingLogicTest
@Test fun blankCode() = assertEquals(PairField.CODE, pairingProblem("", "", false, "https://a.id")?.field)
@Test fun linkNotRecognized() {
    val p = pairingProblem("qrislistener://x", "qrislistener://x", false, "https://a.id")
    assertEquals(PairField.CODE, p?.field); assertTrue(p!!.message.startsWith("QR tidak dikenali"))
}
@Test fun httpRejected() = assertEquals(PairProblem(PairField.SERVER, "Alamat server harus diawali https://"),
    pairingProblem("K7M2Q9XA", "K7M2Q9XA", true, "http://a.id"))
@Test fun valid() = assertNull(pairingProblem("K7M2Q9XA", "K7M2Q9XA", true, "https://a.id"))

// CheckLogicTest
@Test fun groupThousands_cases() {
    assertEquals("", groupThousands("")); assertEquals("0", groupThousands("0"))
    assertEquals("25.000", groupThousands("25000")); assertEquals("1.000.000", groupThousands("1000000"))
}
@Test fun offsets_25000() {
    assertEquals(listOf(0, 1, 2, 4, 5, 6), (0..5).map { originalToTransformed(5, it) })
    assertEquals(listOf(0, 1, 2, 2, 3, 4, 5), (0..6).map { transformedToOriginal(5, it) })
}
@Test fun checkResult_cases() {
    assertEquals(CheckResult.Found("8f3a2c1d…", "Lunas"), checkResultOf(true, "8f3a2c1d9b7e", "paid"))
    assertEquals(CheckResult.Found(null, null), checkResultOf(true, null, null))
    assertEquals(CheckResult.NotFound, checkResultOf(false, null, null))
}

// AppNavTest
@Test fun back_closesSubScreenFirst() =
    assertEquals(NavState(Tab.STATUS), NavState(Tab.STATUS, SubScreen.PERMISSIONS).back())
@Test fun back_fromOtherTab_goesToStatus() = assertEquals(NavState(Tab.STATUS), NavState(Tab.SETTINGS).back())
@Test fun back_fromStatus_exits() = assertNull(NavState(Tab.STATUS).back())
@Test fun openTab_clearsSubScreen() =
    assertEquals(NavState(Tab.CHECK), NavState(Tab.SETTINGS, SubScreen.DISCOVERY).openTab(Tab.CHECK))
@Test fun open_keepsTab() =
    assertEquals(NavState(Tab.STATUS, SubScreen.PERMISSIONS), NavState(Tab.STATUS).open(SubScreen.PERMISSIONS))
@Test fun incomingCheck_opensCheckTab_fromSubScreen() =
    assertEquals(NavState(Tab.CHECK), NavState(Tab.SETTINGS, SubScreen.MERCHANT_APPS).forIncomingCheck())
```

- [ ] **Step 2: Jalankan, pastikan gagal.** `./gradlew testDebugUnitTest --tests "id.qrislistener.app.ui.*"`. Expected: FAIL karena simbol belum ada.
- [ ] **Step 3: Implementasi.** Teks `heroFor` untuk tiap cabang:
  - akses mati: `Hero("Perlu tindakan", "Akses notifikasi belum aktif, jadi pembayaran tidak akan terbaca. Aktifkan lewat daftar di bawah.", BAD)`
  - jam salah: `Hero("Perlu tindakan", "Jam HP tidak sinkron dengan server. Aktifkan waktu otomatis di pengaturan HP agar tanda tangan keamanan diterima.", WARN)`
  - belum pernah kontak: `Hero("Belum terbukti terhubung", "HP sudah terhubung, tetapi belum pernah berhasil menghubungi server. Ketuk \"Tes koneksi ke server\" untuk memastikan.", WARN)`
  - basi: `Hero("Koneksi bermasalah", "Server belum terjangkau sejak $since. Periksa internet HP dan alamat server.", WARN)`
  - normal: `Hero("Mendengarkan", "Siap membaca notifikasi pembayaran dan meneruskannya ke server.", OK)`
  
  `pairingProblem` memakai urutan dan pesan cabang `when` di `onConnect` lama (kode kosong, tautan tidak dikenali, bukan https). `serverHost` memakai `java.net.URI`; host null berarti kembalikan teks asli. `checkResultOf` memotong id menjadi 8 karakter + `…` dan memakai `statusLabel`. Offset: titik disisipkan setelah kelompok pertama berukuran `length % 3` (atau 3 bila nol), lalu tiap 3 digit; offset asli tepat di batas kelompok tetap di depan titik.
- [ ] **Step 4: Jalankan, pastikan lulus.** Perintah sama dengan Step 2. Expected: semua tes lulus, `SigningTest` tetap lulus.
- [ ] **Step 5: Commit.** `git commit -m "feat(android): logika tampilan murni untuk redesign beserta tes"`

### Task 3: Tema, logo, ikon, dan komponen dasar

**Files:**
- Create: `.../app/ui/theme/Theme.kt`, `.../app/ui/components/Components.kt`, drawable logo dan ikon (lihat Struktur file)
- Modify: `res/values/themes.xml`, `res/values-night/themes.xml`, `ui/LegacyScreens.kt` (hapus `QrisTheme` lama, pakai yang baru)

**Interfaces:**
- Produces: `@Composable fun QrisTheme(content: @Composable () -> Unit)`; `data class QrisTokens(val ink2: Color, val line: Color, val surface2: Color, val ok: Color, val okBg: Color, val warn: Color, val warnBg: Color, val bad: Color, val badBg: Color, val accent: Color)`; `val LocalQrisTokens`; `fun Tone.ink(t: QrisTokens): Color`, `fun Tone.bg(t: QrisTokens): Color`.
- Produces komponen: `SectionCard(modifier, tone: Tone? = null, content)`, `KeyValueRow(label: String, value: String, valueColor: Color? = null, leading: Painter? = null)`, `ToneDot(tone: Tone)`, `PrimaryButton(text, onClick, modifier, enabled = true, busy = false, icon: Painter? = null)`, `SecondaryButton(...)` dengan parameter sama, `SwitchRow(label, description, checked, onToggle)`, `NavRow(label, value: String?, onClick)`, `StepBadge(text: String, done: Boolean)`, `AppHeader(deviceName: String?)`.

- [ ] **Step 1: Tema.** `lightColorScheme`/`darkColorScheme` diisi dari tabel token: `primary` = tombol utama, `onPrimary`, `background`, `surface`, `onBackground`, `onSurface`, `onSurfaceVariant` = tinta 2, `outline` = garis, `outlineVariant` = garis, `surfaceContainerHighest` = permukaan (supaya `Card` bawaan tidak abu-ungu), `error` = teks bahaya. `MaterialTheme(shapes = Shapes(small = RoundedCornerShape(8.dp), medium = RoundedCornerShape(14.dp)))`. Mode mengikuti `isSystemInDarkTheme()`.
- [ ] **Step 2: Drawable.** `ic_logo.xml` 24 dp dengan `viewportWidth/Height` 21, dua `path` dari `branding/logo.svg` (`fillType="evenOdd"`, `#0F172A` dan `#16A34A`); versi `drawable-night` dari `logo-dark.svg`. Ikon garis 24 dp memakai path yang sama dengan kanvas (`strokeLineCap="round"`, `strokeLineJoin="round"`, `strokeWidth="2"`, `strokeColor="#000000"`, diwarnai dengan `tint`).
- [ ] **Step 3: `windowBackground`.** Tambah `<item name="android:windowBackground">#FAFAFA</item>` (terang) dan `#171717` (gelap) pada `Theme.QrisListener`.
- [ ] **Step 4: Komponen.** Tulis composable di atas dengan token dari `LocalQrisTokens`; tiap komponen punya `@Preview` terang dan gelap. Teks panjang di `KeyValueRow` memakai `maxLines = 1` dan `TextOverflow.Ellipsis` untuk nilai.
- [ ] **Step 5: Verifikasi.** `./gradlew testDebugUnitTest lintDebug assembleDebug`. Expected: BUILD SUCCESSFUL. Buka preview di Android Studio dan bandingkan warna dengan tabel token.
- [ ] **Step 6: Commit.** `git commit -m "feat(android): tema dan komponen dasar bergaya dashboard"`

### Task 4: Kerangka aplikasi, tab bawah, dan edge-to-edge

**Files:**
- Create: `.../app/ui/AppRoot.kt`
- Modify: `MainActivity.kt`, `ui/AppNav.kt` (tambah `NavStateSaver`)

**Interfaces:**
- Consumes: `NavState` dan fungsinya (Task 2), `AppHeader` (Task 3).
- Produces: `@Composable fun AppRoot(scannedText: String?, deepLink: Uri?, pendingCheckAmount: Long?, onConsumeCheckAmount: () -> Unit, onScan: () -> Unit, onConsumeScan: () -> Unit)` dengan parameter sama seperti `AppScreen`. Slot layar memakai composable lama dari `LegacyScreens.kt` sampai Task 5 sampai 8 menggantinya: Status memakai `StatusSection` + `HealthSection`, Cek dan Pengaturan memakai potongan yang sama untuk sementara.

- [ ] **Step 1: Activity.** Panggil `enableEdgeToEdge()` sebelum `setContent`, lalu `setContent { QrisTheme { AppRoot(...) } }`.
- [ ] **Step 2: `NavStateSaver`.** `listSaver` yang menyimpan `tab.name` dan `sub?.name`; `var nav by rememberSaveable(stateSaver = NavStateSaver) { mutableStateOf(NavState()) }`.
- [ ] **Step 3: Kerangka.** Belum terhubung: layar pairing tanpa tab. Terhubung: `Scaffold(topBar = { AppHeader(...) }, bottomBar = { NavigationBar { 3 item } }, snackbarHost = ...)`. Item aktif memakai warna tinta dan indikator `surface2`. `BackHandler(enabled = nav.back() != null) { nav = nav.back()!! }`. Konten diberi `Modifier.padding(innerPadding).imePadding()`.
- [ ] **Step 4: Nominal dari notifikasi.** `LaunchedEffect(pendingCheckAmount)`: bila tidak null dan sudah terhubung, `nav = nav.forIncomingCheck()`; nilai diteruskan ke layar Cek yang memanggil `onConsumeCheckAmount()` setelah mengisi kolom.
- [ ] **Step 5: QR saat sudah terhubung.** Bila terhubung dan `scannedText` atau `deepLink` tidak null, panggil `onConsumeScan()` tanpa aksi lain.
- [ ] **Step 6: Verifikasi.** `./gradlew testDebugUnitTest lintDebug assembleDebug`. Expected: BUILD SUCCESSFUL. Pasang build debug lokal di emulator API 35 (bukan HP kasir) dan periksa header serta tab tidak tertutup bilah sistem.
- [ ] **Step 7: Commit.** `git commit -m "feat(android): kerangka tiga tab dengan navigasi bawah"`

### Task 5: Layar Status dan daftar izin

**Files:**
- Create: `.../app/ui/status/StatusScreen.kt`, `.../app/ui/setup/SetupChecklist.kt`
- Modify: `ui/AppRoot.kt` (slot Status), `ui/LegacyScreens.kt` (hapus `StatusSection` bagian status, `StatusRow`, `HealthSection`, `PermissionRow`)

**Interfaces:**
- Consumes: `heroFor`, `setupProgress`, `serverHost` (Task 2); komponen (Task 3); `HealthChecks.*`, `QueueDb.get(context).dao().pendingCount()`, `ApiClient(context, prefs).heartbeat(...)`, `WorkScheduler.enqueueSend(context)`.
- Produces: `@Composable fun StatusScreen(prefs: Prefs, onOpen: (SubScreen) -> Unit)`; `@Composable fun SetupChecklist(compact: Boolean, onProgress: (SetupProgress) -> Unit = {})` yang menjalankan pemeriksaan izin dan periksa ulang saat `ON_RESUME`.

- [ ] **Step 1: Kartu status.** `SectionCard(tone = hero.tone bila bukan OK)` berisi `ToneDot` (OK) atau ikon peringatan, judul 22 sp, isi 14 sp. Nilai `since` dari `relativeTime(lastOkAt)`.
- [ ] **Step 2: Daftar izin.** Bila `!progress.complete`, tampilkan `SetupChecklist(compact = true)` tepat di bawah kartu status: judul "Selesaikan izin HP", teks "${done} dari 3", bilah kemajuan hijau, satu baris per izin dengan `StepBadge`, judul, kalimat alasan pendek, dan tombol "Aktifkan" atau "Buka" (padat untuk yang wajib, garis untuk autostart). Autostart vendor hanya muncul bila `HealthChecks.vendorAutostartCandidates()` tidak kosong dan tidak dihitung ke total 3. Catatan gagal buka halaman autostart memakai teks lama.
- [ ] **Step 3: Antrean.** Bila `queueCount > 0`, kartu "${queueCount} notifikasi belum terkirim" dengan "Terkirim otomatis begitu internet tersedia." dan tombol "Kirim sekarang". Peringatan `dropped > 0` memakai teks lama di kartu yang sama.
- [ ] **Step 4: Ringkasan dan aksi.** `KeyValueRow` untuk Kontak server terakhir, Pembayaran terakhir ("belum ada" bila 0), Antrean ("Semua terkirim" warna OK bila 0), Server (`serverHost`). Bila izin lengkap, `NavRow("Izin HP lengkap", "3 dari 3 langkah selesai")` membuka `SubScreen.PERMISSIONS`. Tombol garis "Tes koneksi ke server" dengan hasil di bawahnya.
- [ ] **Step 5: Polling.** Pertahankan loop 10 detik yang lama (antrean, `lastOkAt`, `lastNotificationAt`, `clockWrong`, `dropped`, akses notifikasi, `nowTick`).
- [ ] **Step 6: Verifikasi.** `./gradlew testDebugUnitTest lintDebug assembleDebug`. Expected: BUILD SUCCESSFUL. Preview terang dan gelap untuk empat keadaan: normal, akses mati, belum pernah kontak, antrean 2.
- [ ] **Step 7: Commit.** `git commit -m "feat(android): layar Status baru dengan daftar izin kondisional"`

### Task 6: Layar Hubungkan

**Files:**
- Create: `.../app/ui/pairing/PairingScreen.kt`
- Modify: `ui/AppRoot.kt`, `ui/LegacyScreens.kt` (hapus `PairingCard`, `parsePairInput`, logika `onConnect` dari `AppScreen`)

**Interfaces:**
- Consumes: `pairingProblem` (Task 2), komponen (Task 3).
- Produces: `@Composable fun PairingScreen(scannedText: String?, deepLink: Uri?, onConsumeScan: () -> Unit, onScan: () -> Unit, notice: String?, onPaired: (deviceName: String) -> Unit)`. `parsePairInput` pindah ke file ini sebagai `internal`.

- [ ] **Step 1: Tata letak** sesuai Spesifikasi desain. "Pindai QR pairing" = `PrimaryButton` dengan `ic_scan`. "Pengaturan lanjutan" tertutup secara bawaan; terbuka otomatis bila `discoveryUrl` sudah berisi (dari QR atau prefs).
- [ ] **Step 2: Kesalahan per kolom.** Hasil `pairingProblem` ditampilkan sebagai `isError` + `supportingText` di kolom yang ditunjuk `field`. Kesalahan jaringan (`friendlyError`) tampil di kartu nada BAD di atas tombol "Hubungkan".
- [ ] **Step 3: Alur koneksi.** Salin isi cabang `else` dari `onConnect` lama apa adanya (pair, `savePairing`, `discoveryUrl`, `enqueueSend`). Saat sukses panggil `onPaired(deviceName)`; `AppRoot` menampilkan snackbar `Terhubung sebagai "$deviceName".` lalu tab Status (yang otomatis menampilkan daftar izin).
- [ ] **Step 4: QR masuk.** `LaunchedEffect(scannedText, deepLink)` lama pindah ke sini dengan teks yang sama.
- [ ] **Step 5: Pemberitahuan putus.** Bila `notice` tidak null, tampilkan kartu netral di atas judul (dipakai setelah unpair: "Perangkat diputuskan dari server.").
- [ ] **Step 6: Verifikasi.** `./gradlew testDebugUnitTest lintDebug assembleDebug`. Expected: BUILD SUCCESSFUL. Di emulator: kode kosong menandai kolom Kode pairing; `http://` menandai kolom Alamat server; keyboard tidak menutupi tombol "Hubungkan" (layar bisa digulir).
- [ ] **Step 7: Commit.** `git commit -m "feat(android): layar Hubungkan dengan pindai QR sebagai aksi utama"`

### Task 7: Layar Cek nominal

**Files:**
- Create: `.../app/ui/check/CheckScreen.kt`
- Modify: `ui/AppRoot.kt`, `ui/LegacyScreens.kt` (hapus kartu Cek Nominal)

**Interfaces:**
- Consumes: `groupThousands`, `originalToTransformed`, `transformedToOriginal`, `checkResultOf` (Task 2), `ApiClient(context, prefs).check(amount)`.
- Produces: `class ThousandsTransformation : VisualTransformation`; `@Composable fun CheckScreen(prefs: Prefs, pendingCheckAmount: Long?, onConsumeCheckAmount: () -> Unit)`.

- [ ] **Step 1: Kolom nominal.** `OutlinedTextField` tinggi 64 dp, `prefix = { Text("Rp") }`, teks 28 sp tebal, `KeyboardType.Number`, filter digit saja, `visualTransformation = ThousandsTransformation()`, state `rememberSaveable`.
- [ ] **Step 2: Hasil.** `CheckResult.Found` dengan id: kartu nada OK "Ada, sudah diterima", baris Tagihan (monospace) dan Status (pil). Tanpa id: "Ada, pernah diterima" + "Belum terkait tagihan". `NotFound`: kartu netral "Tidak ditemukan dalam 30 hari terakhir". `Failed`: kartu nada BAD dengan pesan `friendlyError`. Pembungkus hasil memakai `Modifier.semantics { liveRegion = LiveRegionMode.Polite }`.
- [ ] **Step 3: Isi otomatis.** `LaunchedEffect(pendingCheckAmount)` mengisi kolom lalu memanggil `onConsumeCheckAmount()` (sama dengan perilaku lama).
- [ ] **Step 4: Verifikasi.** `./gradlew testDebugUnitTest lintDebug assembleDebug`. Expected: BUILD SUCCESSFUL. Di emulator ketik 25000: tampil "25.000", kursor tidak melompat saat menghapus di tengah.
- [ ] **Step 5: Commit.** `git commit -m "feat(android): layar Cek nominal dengan kartu hasil berwarna"`

### Task 8: Layar Pengaturan dan sub-layar

**Files:**
- Create: `.../app/ui/settings/SettingsScreen.kt`, `.../app/ui/settings/SubScreens.kt`
- Modify: `ui/AppRoot.kt`
- Delete: `ui/LegacyScreens.kt`

**Interfaces:**
- Consumes: komponen (Task 3), `SetupChecklist` (Task 5), `serverHost` (Task 2), `Prefs` (`speakPaid`, `speakUnmatched`, `enabledApps`, `discoveryUrl`, `deviceName`, `api`, `wipe()`), `MerchantApps.ALL`, `Discovery.refresh`, `WorkScheduler.cancelSend`, `ApiClient.APP_VERSION`.
- Produces: `@Composable fun SettingsScreen(prefs: Prefs, onOpen: (SubScreen) -> Unit, onUnpaired: () -> Unit)`; `@Composable fun MerchantAppsScreen(prefs: Prefs)`, `@Composable fun PermissionsScreen()`, `@Composable fun DiscoveryScreen(prefs: Prefs)`.

- [ ] **Step 1: Pengaturan.** Grup sesuai Spesifikasi desain. Nilai baris: Aplikasi merchant = nama aplikasi aktif dipisah koma (dipotong elipsis), Izin HP = "x dari 3 selesai", Alamat server = `serverHost(prefs.api)`, Alamat server otomatis = "Aktif" atau "Belum diatur", Versi aplikasi = `ApiClient.APP_VERSION`.
- [ ] **Step 2: Putus.** Tombol merah dengan `ic_logout`, `AlertDialog` memakai judul dan isi lama, tombol "Putuskan" (warna bahaya) dan "Batal". Konfirmasi menjalankan `prefs.wipe()`, `WorkScheduler.cancelSend(context)`, lalu `onUnpaired()`; `AppRoot` kembali ke Pairing dengan `notice = "Perangkat diputuskan dari server."`.
- [ ] **Step 3: Sub-layar.** Masing-masing punya baris judul dengan tombol kembali (`ic_chevron_right` diputar 180 derajat, `contentDescription = "Kembali"`). Aplikasi merchant: 10 baris `toggleable(role = Role.Checkbox)` tinggi minimal 48 dp. Izin HP: `SetupChecklist(compact = false)` + "Periksa ulang". Alamat server otomatis: kolom dan dua tombol dengan teks status lama.
- [ ] **Step 4: Hapus kode lama.** `LegacyScreens.kt` dihapus; `grep -rn "LegacyScreens\|AppScreen(" android/app/src` harus kosong.
- [ ] **Step 5: Verifikasi.** `./gradlew testDebugUnitTest lintDebug assembleDebug`. Expected: BUILD SUCCESSFUL, tidak ada peringatan lint baru.
- [ ] **Step 6: Commit.** `git commit -m "feat(android): layar Pengaturan dan sub-layar, hapus layar lama"`

### Task 9: Versi, build lokal, dan uji di HP

**Files:**
- Modify: `android/app/build.gradle.kts` (`versionCode` naik 1, `versionName` naik ke minor berikutnya, misalnya `0.3.0`), `android/README.md` (paragraf singkat tentang tiga tab, bila README menjelaskan layar)

- [ ] **Step 1: Naikkan versi** lalu `./gradlew testDebugUnitTest lintDebug assembleDebug`. Expected: BUILD SUCCESSFUL.
- [ ] **Step 2: Build rilis lokal** dengan kunci yang sama (`keystore/keystore.properties` lokal, tidak di-commit): `./gradlew assembleRelease`. Pasang ke HP kasir dengan `adb install -r app/build/outputs/apk/release/app-release.apk`. Jangan uninstall; pairing harus tetap ada setelah pembaruan.
- [ ] **Step 3: Uji di HP (Infinix X6855, Android 16), terang dan gelap:**
  - Setelah pembaruan, aplikasi langsung di tab Status dan masih terhubung (tidak minta pairing ulang).
  - Header dan tab bawah tidak tertutup status bar atau gesture bar; keyboard tidak menutupi kolom nominal.
  - Matikan akses notifikasi: Status menjadi "Perlu tindakan" dan daftar izin muncul; "Aktifkan" membuka pengaturan; kembali ke aplikasi, daftar diperbarui tanpa ketuk "Periksa ulang".
  - Lakukan pembayaran uji kecil: dashboard menandai lunas; "Pembayaran terakhir" berubah dalam 10 detik.
  - Bayar nominal yang tidak cocok, ketuk notifikasi "Pembayaran belum cocok" saat aplikasi di tab Pengaturan > Aplikasi merchant: aplikasi pindah ke tab Cek dengan nominal terisi.
  - Mode pesawat, terima notifikasi, kartu antrean muncul; matikan mode pesawat, "Kirim sekarang", kartu hilang.
  - Tombol kembali: sub-layar ke Pengaturan, Pengaturan ke Status, Status keluar. Rotasi di sub-layar tetap di sub-layar.
  - Sakelar suara dan centang aplikasi merchant tersimpan setelah aplikasi ditutup paksa.
  - Nama perangkat 40 karakter (ubah lewat pairing ulang di emulator, bukan HP kasir) tetap satu baris dengan elipsis.
- [ ] **Step 4: Rencana mundur.** Downgrade APK rilis tidak bisa diandalkan, dan uninstall menghapus pairing. Bila ada masalah di HP kasir: `git revert` commit redesign di cabang perbaikan, naikkan `versionCode` sekali lagi, build rilis lokal dengan kunci yang sama, lalu `adb install -r`.
- [ ] **Step 5: Commit.** `git commit -m "chore(android): versi 0.3.0 untuk redesign tampilan"`. Push dan PR hanya setelah pemilik menyetujui.
