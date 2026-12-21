# Listener Tetap Jalan di Latar Belakang (HP Infinix) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Pembayaran terbaca dalam beberapa detik walau QRISTrack tidak dibuka, dan bila HP tetap membekukan aplikasi, kasir langsung tahu dan dipandu memperbaikinya.

**Architecture:** Akar masalahnya pengaturan baterai HP Transsion, bukan kode, jadi perbaikan utama ada di pengaturan HP (Task 1 dan 2, dikerjakan pemilik). Kode menambah tiga hal: pendeteksi pembekuan berbasis `SystemClock.uptimeMillis()` di listener, peringatan di tab Status beserta panduan dan tes latar 5 menit di Izin HP, dan (hanya bila masih gagal) alarm pembangun tiap 60 detik. Server dan web tidak diubah.

**Tech Stack:** Kotlin 2.0.20, Jetpack Compose Material3 (compose-bom 2024.09.00), AGP 8.5.2, JUnit 4, AlarmManager (Task 6).

**Spec:** bagian Analisis di bawah ini (bukti log ngrok 2026-12-21 dan https://dontkillmyapp.com/tecno).

## Analisis

**Gejala.** Pembayaran baru tercatat Lunas saat QRISTrack dibuka. Bukti dari log ngrok (event membawa `postedAt` = notifikasi DANA muncul dan `queuedAt` = listener memprosesnya):

| Versi | Notifikasi DANA | Diproses listener | Jeda | Keterangan |
|---|---|---|---|---|
| 0.3.0 | 07:05:27 | 07:07:07 | 100 detik | heartbeat berhenti 06:58:25 sampai 07:07:08 |
| 0.3.0 | 07:08:42 | 07:08:49 | 7 detik | aplikasi sedang dibuka |
| 0.3.1 | 07:18:35 | 07:19:16 | 41 detik | heartbeat berhenti 07:17:19 sampai 07:21:07 |

Server dan pengiriman cepat (jawaban server 4 sampai 23 ms, kirim 1 detik setelah diproses). Lambatnya terjadi sebelum listener menerima notifikasi: proses QRISTrack dibekukan dan baru dicairkan saat aplikasi dibuka, lalu callback yang tertahan dikirim sekaligus.

**Penyebab.** HP Infinix memakai XOS buatan Transsion. Menurut dontkillmyapp.com (halaman Tecno, keluarga Transsion yang sama), pengaturan baterai Transsion membekukan aplikasi, termasuk timer dan layanan latar depan, sampai pengguna kembali ke aplikasi, dan halaman itu menyatakan tidak ada solusi dari sisi developer. Ini cocok dengan 0.3.1: layanan latar depan dari PR #30 sudah ada, tetapi proses tetap dibekukan. PR #30 tetap berguna (Android biasa memang mensyaratkannya), tetapi tidak cukup di XOS.

**Solusi, berurutan menurut dampak:**
1. Pengaturan HP oleh pemilik (Task 2): matikan penghematan daya aplikasi Transsion untuk QRISTrack, baterai Tidak dibatasi, izinkan berjalan di latar dan auto-start, kunci di daftar aplikasi terbaru. Ini satu-satunya perbaikan yang dijamin sumber di atas.
2. Deteksi dan panduan di aplikasi (Task 3 sampai 5): aplikasi mengukur sendiri kapan ia dibekukan, memperingatkan di tab Status, memandu langkah Task 2 di HP, dan menyediakan tes latar 5 menit untuk membuktikan pengaturan sudah benar. Tanpa ini masalah yang sama diam-diam kembali setelah pembaruan XOS atau HP diganti.
3. Alarm pembangun (Task 6, bersyarat): hanya bila setelah langkah 1 tes latar masih gagal. Menerima intent mencairkan proses di Android biasa; di XOS belum pasti, jadi diukur dulu.

**Di luar cakupan:** push FCM untuk membangunkan HP (butuh proyek Firebase milik pemilik dan kredensial server, dan XOS punya "Screen off push block" yang bisa menahannya), perubahan server atau dasbor (server sudah mencatat `device.offline` setelah 7 menit tanpa kontak).

**Sudah selesai sebelum rencana ini:** PR #30 (commit 457519a, 0.3.1): layanan latar depan dimulai saat aplikasi dibuka dan setelah pairing, kegagalannya tampil di Status.

## Global Constraints

- Kerja di cabang `fix/listener-tetap-hidup` (PR #30), worktree `C:\MY FOLDER\QRIS-TRACKING\wt-rencana-redesign-android`.
- Semua teks UI berbahasa Indonesia. Tidak ada em dash di kode, dokumen, maupun pesan commit.
- Commit tanpa trailer Co-Authored-By.
- Tanpa dependensi baru. minSdk 26, targetSdk 35. Identitas teknis tetap: paket `id.qrislistener.app`, kelas `QrisListenerService`.
- Server (`server/`) dan web (`web/`) tidak diubah.
- Interval heartbeat dari server: 180 detik (`heartbeatSeconds`).
- Perintah verifikasi (git-bash): `cd android && JAVA_HOME="/c/Program Files/Java/jdk-21" ./gradlew testDebugUnitTest lintDebug assembleDebug --console=plain`. Lulus = BUILD SUCCESSFUL, 0 tes gagal, lint 0 error tanpa peringatan baru.
- HP kasir hanya dipasangi build debug lokal (kunci `~/.android/debug.keystore`) sebagai pembaruan. Jangan pasang artefak `apk-debug` dari CI, jangan uninstall.
- Push, PR, dan merge hanya dengan persetujuan pemilik per tindakan.

## Review Focus

1. HP tidur pulas dengan layar mati lama (CPU suspend) tidak boleh dilaporkan sebagai pembekuan: deteksi memakai `uptimeMillis`, yang berhenti saat suspend. Dipaku tes `deepSleep_isNotFrozen` (Task 3).
2. HP direstart di antara dua tick tidak boleh dilaporkan sebagai pembekuan. Dipaku tes `reboot_isNotFrozen` (Task 3).
3. Akses notifikasi dimatikan lalu dinyalakan lagi tidak boleh dihitung sebagai pembekuan: baseline tick direset di `onListenerDisconnected` (Task 4, dicek manual).
4. Hasil tes latar dibaca sebelum tick yang tertunda sempat jalan setelah proses dicairkan. Evaluasi ditunda 3 detik setelah layar terbuka (Task 5, dicek di HP).
5. Pembekuan lama yang sudah dibereskan tidak boleh terus memerahkan tab Status: tes latar yang lolos menghapusnya. Dipaku tes `frozenBeforePassedTest_isCleared` (Task 3).

---

### Task 1: Diagnosis di HP (pemilik, 5 menit)

Tidak ada kode. Tujuannya memastikan gejala sebelum mengubah pengaturan, supaya hasil Task 2 bisa dibandingkan.

- [ ] **Step 1:** Pastikan 0.3.1 terpasang dan aplikasi sudah dibuka sekali. Tarik panel notifikasi. Catat: apakah notifikasi "QRISTrack aktif" ada.
- [ ] **Step 2:** Tekan Home, kunci layar, tunggu 7 menit tanpa membuka QRISTrack. Server dan tunnel harus menyala.
- [ ] **Step 3:** Pengendali (Claude) membaca log ngrok `http://127.0.0.1:4040/api/requests/http`: catat jarak antar `POST /v1/listener/heartbeat` dari UA `QRISTrack/0.3.1`. Jarak lebih dari 4 menit = proses dibekukan.
- [ ] **Step 4 (opsional, bila HP tersambung adb):** jalankan dan catat keluarannya:
  - `adb shell dumpsys activity services id.qrislistener.app` (cari `isForeground=true`)
  - `adb shell cmd appops get id.qrislistener.app RUN_ANY_IN_BACKGROUND`
  - `adb shell am get-standby-bucket id.qrislistener.app`
  - `adb shell dumpsys deviceidle whitelist` (cari `id.qrislistener.app`)
- [ ] **Step 5:** Catat hasil di ringkasan PR #30 (bagian Belum diuji).

### Task 2: Pengaturan HP Infinix dan uji bayar di latar (pemilik, 10 menit)

Tidak ada kode. Nama menu bisa sedikit berbeda menurut versi XOS; ikuti yang paling mirip.

- [ ] **Step 1:** Pengaturan > Battery Lab > Battery Saving Settings: matikan "Power Saving Management For Apps", atau keluarkan QRISTrack dari daftarnya.
- [ ] **Step 2:** Info aplikasi QRISTrack > Baterai: pilih "Tidak dibatasi" (Unrestricted) dan izinkan aktivitas latar belakang.
- [ ] **Step 3:** Phone Master > Toolbox > Auto-start management: izinkan QRISTrack berjalan di latar belakang.
- [ ] **Step 4:** Buka daftar aplikasi terbaru, kunci QRISTrack (ikon gembok).
- [ ] **Step 5:** Phone Master: matikan "Screen off push block", "Screen off sleep", dan Battery Saver. Jangan aktifkan Power Marathon.
- [ ] **Step 6:** Buka QRISTrack sekali, tekan Home, kunci layar 5 menit. Bayar tagihan kecil dari akun DANA lain tanpa membuka QRISTrack.
- [ ] **Step 7:** Lulus bila halaman tagihan Lunas dalam 10 detik dan log ngrok menunjukkan `queuedAt - postedAt` di bawah 5 detik serta heartbeat tanpa jeda lebih dari 4 menit. Catat hasilnya: Task 6 hanya dikerjakan bila langkah ini gagal.

### Task 3: Logika pendeteksi pembekuan dan tes latar

**Files:**
- Create: `android/app/src/main/java/id/qrislistener/app/listener/FreezeDetector.kt`
- Test: `android/app/src/test/java/id/qrislistener/app/listener/FreezeDetectorTest.kt`

**Interfaces:**
- Produces (semua fungsi murni, tanpa Android API):
  - `const val ALIVE_TICK_MS = 30_000L`, `const val FROZEN_GAP_MS = 90_000L`, `const val FROZEN_RECENT_MS = 24 * 60 * 60_000L`, `const val BG_TEST_MS = 5 * 60_000L`
  - `fun frozenGapMs(prevUptime: Long, prevElapsed: Long, nowUptime: Long, nowElapsed: Long): Long` mengembalikan lama proses tidak berjalan padahal CPU menyala; 0 bila `prevUptime <= 0`, bila `nowUptime < prevUptime` atau `nowElapsed < prevElapsed` (restart), atau bila jeda `<= FROZEN_GAP_MS`.
  - `fun recentFrozenMinutes(lastFrozenAt: Long, lastFrozenGapMs: Long, now: Long, clearedAt: Long): Long` mengembalikan menit pembekuan (dibulatkan ke atas) bila `lastFrozenAt > clearedAt` dan `now - lastFrozenAt <= FROZEN_RECENT_MS`, selain itu 0.
  - `sealed interface BgTestResult` dengan `data object Idle`, `data class Running(val remainingMs: Long)`, `data object Passed`, `data class Failed(val gapMin: Long)`.
  - `fun bgTestResult(startedAt: Long, now: Long, lastFrozenAt: Long, lastFrozenGapMs: Long): BgTestResult`: `startedAt <= 0` = Idle; `lastFrozenAt >= startedAt` = Failed(menit dibulatkan ke atas), walau 5 menit belum lewat; `now - startedAt < BG_TEST_MS` = Running(sisa); selain itu Passed.

- [ ] **Step 1: Tulis tes yang gagal**

```kotlin
class FreezeDetectorTest {
    @Test fun noBaseline_isNotFrozen() = assertEquals(0L, frozenGapMs(0, 0, 50_000, 50_000))
    @Test fun normalTick_isNotFrozen() = assertEquals(0L, frozenGapMs(10_000, 10_000, 40_000, 40_000))
    @Test fun exactlyThreshold_isNotFrozen() = assertEquals(0L, frozenGapMs(10_000, 10_000, 100_000, 100_000))
    @Test fun awakeGap_isFrozen() = assertEquals(100_000L, frozenGapMs(10_000, 10_000, 110_000, 110_000))
    @Test fun deepSleep_isNotFrozen() = assertEquals(0L, frozenGapMs(10_000, 10_000, 40_000, 610_000))
    @Test fun reboot_isNotFrozen() {
        assertEquals(0L, frozenGapMs(500_000, 500_000, 20_000, 20_000))
        assertEquals(0L, frozenGapMs(500_000, 900_000, 600_000, 30_000))
    }
    @Test fun recent_roundsUp() = assertEquals(2L, recentFrozenMinutes(1_000, 95_000, 2_000, 0))
    @Test fun recent_reportsMinutes() = assertEquals(4L, recentFrozenMinutes(1_000, 240_000, 2_000, 0))
    @Test fun olderThanADay_isCleared() = assertEquals(0L, recentFrozenMinutes(1_000, 245_000, 1_000 + FROZEN_RECENT_MS + 1, 0))
    @Test fun frozenBeforePassedTest_isCleared() = assertEquals(0L, recentFrozenMinutes(1_000, 245_000, 2_000, 1_500))
    @Test fun bgTest_idle() = assertEquals(BgTestResult.Idle, bgTestResult(0, 9_000, 0, 0))
    @Test fun bgTest_running() = assertEquals(BgTestResult.Running(BG_TEST_MS - 60_000), bgTestResult(1_000, 61_000, 0, 0))
    @Test fun bgTest_passed() = assertEquals(BgTestResult.Passed, bgTestResult(1_000, 1_000 + BG_TEST_MS, 500, 120_000))
    @Test fun bgTest_failsEarlyOnFreeze() = assertEquals(BgTestResult.Failed(2), bgTestResult(1_000, 61_000, 50_000, 120_000))
}
```

- [ ] **Step 2:** Jalankan `./gradlew testDebugUnitTest --tests '*FreezeDetectorTest*' --console=plain`. Diharapkan: gagal kompilasi, fungsi belum ada.
- [ ] **Step 3:** Tulis `FreezeDetector.kt` sesuai Interfaces. Menit = `ceil(gapMs / 60_000)`.
- [ ] **Step 4:** Jalankan tes yang sama. Diharapkan: 14 tes lolos.
- [ ] **Step 5: Commit**

```bash
git add android/app/src/main/java/id/qrislistener/app/listener/FreezeDetector.kt android/app/src/test/java/id/qrislistener/app/listener/FreezeDetectorTest.kt
git commit -m "feat(android): logika deteksi pembekuan proses dan tes latar"
```

### Task 4: Pasang pendeteksi di listener, heartbeat, dan tab Status

**Files:**
- Modify: `android/app/src/main/java/id/qrislistener/app/Prefs.kt`
- Modify: `android/app/src/main/java/id/qrislistener/app/listener/QrisListenerService.kt`
- Modify: `android/app/src/main/java/id/qrislistener/app/work/PeriodicWorker.kt`
- Modify: `android/app/src/main/java/id/qrislistener/app/ui/status/StatusLogic.kt`, `StatusScreen.kt`
- Test: `android/app/src/test/java/id/qrislistener/app/ui/status/StatusLogicTest.kt`

**Interfaces:**
- Consumes: `frozenGapMs`, `recentFrozenMinutes`, `ALIVE_TICK_MS` (Task 3).
- Produces: Prefs `aliveTickUptime: Long`, `aliveTickElapsed: Long`, `lastFrozenAt: Long` (waktu dinding), `lastFrozenGapMs: Long`, `bgTestStartedAt: Long`, `bgTestPassedAt: Long`, semuanya default 0 dan ikut terhapus oleh `wipe()`. `heroFor(accessOn, keepAliveFailed, frozenMin: Long, clockWrong, lastOkAt, now, since)`.

- [ ] **Step 1: Tulis tes yang gagal** di `StatusLogicTest.kt`: ubah semua panggilan `heroFor` lama dengan `frozenMin = 0` sebagai argumen ketiga, lalu tambahkan:

```kotlin
@Test fun frozen_isBad_withMinutes() {
    val h = heroFor(true, false, 4, false, NOW, NOW, "")
    assertEquals("Perlu tindakan", h.title); assertEquals(Tone.BAD, h.tone)
    assertTrue(h.body.startsWith("HP sempat membekukan QRISTrack selama 4 menit"))
}
@Test fun keepAliveFailed_winsOverFrozen() =
    assertTrue(heroFor(true, true, 4, false, NOW, NOW, "").body.startsWith("Android tidak mengizinkan"))
@Test fun frozen_winsOverClock() =
    assertTrue(heroFor(true, false, 4, true, NOW, NOW, "").body.startsWith("HP sempat membekukan"))
```

- [ ] **Step 2:** Jalankan `./gradlew testDebugUnitTest --tests '*StatusLogicTest*' --console=plain`. Diharapkan: gagal kompilasi.
- [ ] **Step 3:** Di `heroFor`, tambahkan cabang setelah cabang `now - lastOkAt > STALE_MS` dan sebelum `else` (pembekuan lampau tidak boleh menutupi penghalang yang sedang aktif), teks persis: judul `"Perlu tindakan"`, isi `"HP sempat membekukan QRISTrack selama $frozenMin menit, jadi pembayaran terlambat terbaca. Buka Pengaturan, Izin HP, lalu ikuti panduan \"Supaya tetap jalan di latar\"."`, `Tone.BAD`.
- [ ] **Step 4:** Di `StatusScreen`, hitung `frozenMin = recentFrozenMinutes(prefs.lastFrozenAt, prefs.lastFrozenGapMs, now, prefs.bgTestPassedAt)` saat awal dan di loop 10 detik yang sudah ada.
- [ ] **Step 5:** Di `QrisListenerService`: tambah `aliveJob` yang dimulai di `onListenerConnected`, berulang tiap `ALIVE_TICK_MS`: hitung `frozenGapMs` dari Prefs dan `SystemClock.uptimeMillis()`/`elapsedRealtime()`, bila lebih dari 0 simpan `lastFrozenAt = System.currentTimeMillis()` dan `lastFrozenGapMs`, lalu simpan tick sekarang. Di `onListenerDisconnected`: batalkan `aliveJob` dan set `aliveTickUptime = 0` (Review Focus 3).
- [ ] **Step 6:** Tambahkan `"frozenGapSec"` (= `lastFrozenGapMs / 1000`) dan `"lastFrozenAt"` ke payload heartbeat di `QrisListenerService.sendHeartbeat` dan `PeriodicWorker.heartbeatPayload`, supaya pembekuan terlihat di log tanpa mengubah server.
- [ ] **Step 7:** Jalankan perintah verifikasi Global Constraints. Diharapkan lulus.
- [ ] **Step 8: Commit**

```bash
git add android/app/src/main/java/id/qrislistener/app android/app/src/test/java/id/qrislistener/app/ui/status/StatusLogicTest.kt
git commit -m "feat(android): catat pembekuan proses dan peringatkan di tab Status"
```

### Task 5: Panduan penghematan daya dan tes latar di Izin HP

**Files:**
- Create: `android/app/src/main/java/id/qrislistener/app/ui/settings/BackgroundGuide.kt`
- Modify: `android/app/src/main/java/id/qrislistener/app/health/HealthChecks.kt`
- Modify: `android/app/src/main/java/id/qrislistener/app/ui/settings/SubScreens.kt` (`PermissionsScreen`)
- Test: `android/app/src/test/java/id/qrislistener/app/health/HealthChecksTest.kt`

**Interfaces:**
- Consumes: `bgTestResult`, `BgTestResult`, `BG_TEST_MS` (Task 3); Prefs `bgTestStartedAt`, `bgTestPassedAt`, `lastFrozenAt`, `lastFrozenGapMs` (Task 4); `HealthChecks.openVendorAutostartSettings` (sudah ada).
- Produces: `fun isTranssionBrand(manufacturer: String, brand: String): Boolean` (murni, di `HealthChecks`), `fun HealthChecks.openAppDetails(context: Context)`, composable `BackgroundGuideCard(prefs: Prefs)`.

- [ ] **Step 1: Tulis tes yang gagal**

```kotlin
class HealthChecksTest {
    @Test fun transsionBrands() {
        assertTrue(isTranssionBrand("INFINIX MOBILITY LIMITED", "Infinix"))
        assertTrue(isTranssionBrand("TECNO", "TECNO")); assertTrue(isTranssionBrand("itel", "itel"))
        assertFalse(isTranssionBrand("Xiaomi", "Redmi"))
    }
}
```

- [ ] **Step 2:** Jalankan `--tests '*HealthChecksTest*'`. Diharapkan: gagal kompilasi.
- [ ] **Step 3:** Tambahkan `isTranssionBrand` (cek kata `infinix`, `tecno`, `itel`, `transsion`, huruf kecil) dan pakai di `vendorAutostartCandidates`. Tambahkan `openAppDetails` (pindahkan cadangan `ACTION_APPLICATION_DETAILS_SETTINGS` yang sudah ada ke fungsi ini dan panggil dari `openVendorAutostartSettings`).
- [ ] **Step 4:** Tulis `BackgroundGuideCard` sebagai `SectionCard` di bawah checklist pada `PermissionsScreen`. Judul `"Supaya tetap jalan di latar"`. Untuk HP Transsion tampilkan pengantar dan lima langkah dengan teks persis Task 2 Step 1 sampai 5, didahului `"HP Infinix, Tecno, dan itel membekukan aplikasi di latar untuk menghemat baterai, sehingga pembayaran baru terbaca saat QRISTrack dibuka. Atur sekali langkah berikut (nama menu bisa sedikit berbeda):"`, dengan tombol `"Buka info aplikasi"` (`openAppDetails`) di langkah 2 dan `"Buka Phone Master"` (`openVendorAutostartSettings`) di langkah 3. HP lain cukup satu kalimat: `"Pastikan QRISTrack tidak dibatasi baterai dan diizinkan mulai otomatis."`
- [ ] **Step 5:** Di kartu yang sama, tes latar berdasarkan `bgTestResult`, dievaluasi 3 detik setelah layar terbuka lalu tiap 10 detik:
  - Idle: teks `"Tes ini memastikan HP tidak membekukan QRISTrack. Setelah mulai, buka aplikasi lain dan pakai HP seperti biasa dengan layar menyala selama 5 menit, lalu buka QRISTrack lagi."` dan tombol `"Mulai tes 5 menit"` (set `bgTestStartedAt = now` dan `bgTestStartUptime = uptimeMillis()`).
  - Running: `"Tes berjalan. Kembali setelah $m menit lagi."` (`m` = sisa waktu dibulatkan ke atas) dan tombol `"Batalkan tes"` (set `bgTestStartedAt = 0` dan `bgTestStartUptime = 0`).
  - Passed, tiga tampilan berurutan, semuanya dengan tombol `"Ulangi tes"`: (a) detak belum segar: `"Memeriksa hasil tes... Bila tidak berubah dalam 1 menit, pastikan akses notifikasi aktif, lalu ulangi tes."`; (b) segar tetapi `!awakeEnough(bgTestStartUptime, uptimeMillis())` (CPU tertidur, uptime berhenti): `"Belum pasti: HP tertidur selama tes, jadi pembekuan tidak terukur. Ulangi dengan layar tetap menyala."`, `bgTestPassedAt` tidak ditulis; (c) segar dan cukup terjaga: `"Lolos: QRISTrack tetap berjalan selama 5 menit di latar."` warna OK; set `bgTestPassedAt = now` sekali.
  - Failed: `"Gagal: HP membekukan QRISTrack selama $gap menit. Periksa lagi langkah di atas, lalu ulangi tes."` warna BAD; tombol `"Ulangi tes"`.
  - Hasil dibacakan TalkBack (`liveRegion = LiveRegionMode.Polite`), seperti kartu hasil lain.
- [ ] **Step 6:** Jalankan perintah verifikasi Global Constraints. Diharapkan lulus.
- [ ] **Step 7: Commit**

```bash
git add android/app/src/main/java/id/qrislistener/app android/app/src/test/java/id/qrislistener/app/health/HealthChecksTest.kt
git commit -m "feat(android): panduan penghematan daya Infinix dan tes latar 5 menit"
```

### Task 6 (bersyarat): Alarm pembangun tiap 60 detik

Kerjakan hanya bila Task 2 Step 7 gagal, atau tes latar Task 5 tetap Gagal di HP setelah pengaturan Task 2. Bila tidak perlu, lewati dan catat keputusannya di PR.

**Files:**
- Create: `android/app/src/main/java/id/qrislistener/app/work/KeepAliveAlarm.kt`
- Modify: `android/app/src/main/AndroidManifest.xml`, `QrisListenerService.kt`, `ui/settings/SettingsScreen.kt` (alur putuskan perangkat)

**Interfaces:**
- Produces: `object KeepAliveAlarm { const val INTERVAL_MS = 60_000L; fun schedule(context: Context); fun cancel(context: Context) }` dan `class KeepAliveAlarm.Receiver : BroadcastReceiver` (manifest `exported="false"`).

- [ ] **Step 1:** `schedule` memakai `setExactAndAllowWhileIdle(ELAPSED_REALTIME_WAKEUP, elapsedRealtime() + INTERVAL_MS, ...)` bila `canScheduleExactAlarms()`, selain itu `setAndAllowWhileIdle`. Manifest menambah `SCHEDULE_EXACT_ALARM`. `Receiver.onReceive` memanggil `schedule` lagi dan `WorkScheduler.enqueueSend`.
- [ ] **Step 2:** Panggil `schedule` di `onListenerConnected` dan `keepAlive`; panggil `cancel` saat putuskan perangkat.
- [ ] **Step 3:** Jalankan perintah verifikasi Global Constraints. Diharapkan lulus.
- [ ] **Step 4:** Uji di HP dengan tes latar dan bayar di latar (Task 8). Lulus bila tes latar Lolos atau jeda `queuedAt - postedAt` paling lama 70 detik. Bila tidak membaik, revert commit ini dan catat di PR.
- [ ] **Step 5: Commit**

```bash
git add android/app/src/main/java/id/qrislistener/app android/app/src/main/AndroidManifest.xml
git commit -m "feat(android): alarm pembangun tiap 60 detik untuk HP yang membekukan aplikasi"
```

### Task 7: Dokumentasi dan versi 0.3.2

**Files:**
- Modify: `android/app/build.gradle.kts` (versionCode 11, versionName "0.3.2")
- Modify: `android/README.md`
- Modify: `docs-site/menghubungkan-hp.html`

- [ ] **Step 1:** Di `android/README.md` tambahkan bagian `## HP Infinix, Tecno, dan itel` berisi lima langkah Task 2, tes latar di Pengaturan > Izin HP, dan arti peringatan "HP sempat membekukan QRISTrack" di tab Status. Tautkan https://dontkillmyapp.com/tecno sebagai sumber.
- [ ] **Step 2:** Tambahkan bagian yang sama, lebih ringkas, di `docs-site/menghubungkan-hp.html` mengikuti struktur bagian yang ada.
- [ ] **Step 3:** Jalankan `python docs-site/check_docs.py` dan perintah verifikasi Global Constraints. Diharapkan keduanya lulus.
- [ ] **Step 4: Commit**

```bash
git add android/app/build.gradle.kts android/README.md docs-site/menghubungkan-hp.html
git commit -m "docs: panduan HP Infinix agar QRISTrack jalan di latar, versi 0.3.2"
```

### Task 8: Uji di HP dan selesaikan PR (pemilik dan pengendali)

- [ ] **Step 1:** Pengendali menyalin APK debug ke `C:\MY FOLDER\QRIS-TRACKING\apk\QRISTrack-0.3.2-debug.apk` setelah memastikan versi 0.3.2 dan sidik jari kunci sama dengan build sebelumnya.
- [ ] **Step 2:** Pemilik memasangnya sebagai pembaruan, membuka aplikasi sekali, lalu menjalankan tes latar 5 menit dengan layar tetap menyala (buka aplikasi lain, pakai HP seperti biasa). Lulus = "Lolos"; "Belum pasti" berarti HP tertidur, ulangi dengan layar menyala.
- [ ] **Step 3:** Tiga pembayaran kecil tanpa membuka QRISTrack: (a) aplikasi di latar, layar menyala; (b) layar terkunci 5 menit; (c) layar terkunci 30 menit. Lulus bila tiap tagihan Lunas dalam 10 detik dan log ngrok menunjukkan `queuedAt - postedAt` di bawah 5 detik.
- [ ] **Step 4:** Log ngrok selama 30 menit: heartbeat tanpa jeda lebih dari 4 menit dan `lastFrozenAt` tidak berubah selama 30 menit.
- [ ] **Step 5 (kontrol negatif):** sebelum mengubah pengaturan Task 2 (atau dengan penghematan daya dinyalakan lagi sebentar), jalankan tes latar sekali. Hasilnya harus "Gagal" atau "Belum pasti"; bila "Lolos", tes tidak membuktikan apa pun dan perlu ditinjau.
- [ ] **Step 6 (cakupan deteksi):** untuk tiap pembayaran di Step 3, catat apakah tab Status memperingatkan pembekuan. Pembayaran terlambat tanpa peringatan berarti detektor buta pada kondisi itu; catat di PR sebagai bahan Task 6.
- [ ] **Step 7:** akses notifikasi dimatikan lalu dinyalakan lagi: tab Status tidak boleh menampilkan peringatan pembekuan karenanya.
- [ ] **Step 8:** restart HP tanpa membuka QRISTrack: cek notifikasi "QRISTrack aktif", lalu bayar sekali. Catat hasilnya.
- [ ] **Step 9:** Perbarui deskripsi PR #30 (hasil uji, keputusan Task 6), push dengan persetujuan pemilik, lalu tunggu keputusan merge dari pemilik.
