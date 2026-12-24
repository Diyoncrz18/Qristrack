# Aplikasi Android QRISTrack

Aplikasi listener notifikasi pembayaran QRIS untuk server
self-hosted di folder `../server`. Kotlin + Jetpack Compose,
minSdk 26, targetSdk 35.

## Fitur

- **Pairing** dengan kode sekali pakai dari dashboard (ketik manual,
  pindai QR, atau tautan `qrislistener://pair?code=…&api=…`).
  Secret perangkat disimpan terenkripsi AES-256-GCM di Android Keystore.
- **Listener** (`NotificationListenerService`) untuk 10 aplikasi
  merchant: GoPay Merchant, Shopee Partner, DANA, InterActive QRIS,
  InstaQRIS, Merchant BCA, Livin' Merchant, BRI Merchant, BYOND BSI,
  Grab Merchant. Ekstraksi teks dari extras + fallback RemoteViews,
  truncasi 300/2.000 char, dedupe UUID deterministik dari `key|postTime`.
- **Antrean Room** (`queue.db`) + `SendWorker` (WorkManager): batch
  maks 50 event / 48 KiB, belah batch saat 413, buang event pada 4xx
  permanen, pruning 7 hari, request ditandatangani HMAC-SHA256 dengan
  deteksi jam salah via header `Date` server.
- **Heartbeat** dua jalur: loop selama service terhubung (interval
  dari config server) + `PeriodicWorker` 15 menit (sekaligus watchdog
  rebind listener).
- **TTS** "Lunas, … rupiah" (angka→kata Indonesia, locale id-ID),
  notifikasi untuk pembayaran belum cocok.
- **Cek nominal** 30 hari, toggle aplikasi merchant yang dipantau,
  halaman kesehatan perangkat (akses notifikasi, baterai, autostart
  vendor: Xiaomi/Oppo/Vivo/Huawei/Transsion/Asus).
- **Deteksi pembekuan** oleh HP dan **tes latar 5 menit** di
  Pengaturan > Izin HP; peringatan tampil di tab Status.

## HP Infinix, Tecno, dan itel

HP Transsion (XOS) sering membekukan aplikasi di latar, jadi
pembayaran terbaca terlambat. Lakukan lima langkah ini (nama menu bisa sedikit berbeda):

1. Pengaturan > Battery Lab > Battery Saving Settings: matikan "Power Saving Management For Apps", atau keluarkan QRISTrack dari daftarnya.
2. Info aplikasi QRISTrack > Baterai: pilih "Tidak dibatasi" (Unrestricted) dan izinkan aktivitas latar belakang.
3. Phone Master > Toolbox > Auto-start management: izinkan QRISTrack berjalan di latar belakang.
4. Buka daftar aplikasi terbaru, kunci QRISTrack (ikon gembok).
5. Phone Master: matikan "Screen off push block", "Screen off sleep", dan Battery Saver. Jangan aktifkan Power Marathon.

Kartu **Supaya tetap jalan di latar** di Pengaturan > Izin HP memuat
langkah yang sama, dengan tombol **Buka info aplikasi** dan
**Buka Phone Master**.

### Tes latar 5 menit

1. Di kartu itu, ketuk **Mulai tes 5 menit**.
2. Buka aplikasi lain dan pakai HP seperti biasa dengan layar menyala selama 5 menit.
3. Buka QRISTrack lagi.

Hasilnya:

- "Lolos: QRISTrack tetap berjalan selama 5 menit di latar."
- "Gagal: HP membekukan QRISTrack selama N menit." Ulangi langkah di atas.
- "Belum pasti: HP tertidur selama tes, jadi pembekuan tidak terukur." Ulangi dengan layar tetap menyala.
- "Memeriksa hasil tes... Bila tidak berubah dalam 1 menit, pastikan akses notifikasi aktif, lalu ulangi tes." Ketuk **Ulangi tes** setelah memastikan akses notifikasi aktif.

### Peringatan di tab Status

Peringatan **Perlu tindakan** dengan teks "HP sempat membekukan
QRISTrack selama N menit" berarti HP menahan aplikasi selama N menit,
sehingga pembayaran terbaca terlambat. Peringatan tampil 24 jam
setelah pembekuan, atau sampai tes latar lolos. Buka Pengaturan,
Izin HP, lalu ikuti langkah di atas.

Sumber: [dontkillmyapp.com/tecno](https://dontkillmyapp.com/tecno).

## Build

Butuh JDK 17 atau lebih baru + Android SDK (platform 37.1, build-tools 36).
`./gradlew` mengunduh Gradle 9.9.4 sendiri; AGP 9.5 memasang platform yang
belum ada bila lisensi SDK sudah diterima.

```bash
./gradlew assembleDebug
# APK: app/build/outputs/apk/debug/app-debug.apk
```

> Catatan: build terverifikasi di VM Muse (1 Desember 2026) setelah
> izin `other_tcp` diubah ke Ask. Di VM itu build memerlukan
> `GRADLE_OPTS=-Djava.net.preferIPv4Stack=true`,
> `GRADLE_USER_HOME=~/workspace/tools/gradle-home`, dan
> `-Dorg.gradle.native=false`.

## Tampilan

Saat belum terhubung, layar pertama meminta **Hubungkan HP ini ke
server**. Tombol pindai QR adalah aksi utama; isian manual ada di
bawah **atau isi manual**. Setelah terhubung, aplikasi memakai tiga
tab di bawah: **Status** (koneksi, langkah izin jika belum lengkap,
antrean yang belum terkirim, ringkasan, dan tes koneksi), **Cek
nominal** (memeriksa apakah sebuah nominal masuk dalam 30 hari
terakhir; mengetuk notifikasi "Pembayaran belum cocok" mengisi
nominal itu), dan **Pengaturan** (suara, aplikasi merchant, izin,
alamat server otomatis, serta putus dari server). Dashboard web
tetap dipakai untuk membuat tagihan dan melihat data.

## Pemakaian

1. Jalankan server (`../docker-compose.yml`), daftar merchant,
   tambahkan QRIS, buat kode pairing di halaman Perangkat.
2. Di aplikasi: isi alamat server (`https://…`), masukkan/pindai kode
   pairing, hubungkan.
3. Aktifkan **akses notifikasi** untuk QRISTrack dan izinkan
   baterai tanpa batas (tab Status memandu langkah yang belum
   lengkap).
4. Buat tagihan di dashboard, pelanggan membayar QRIS, lalu pembayaran
   terdeteksi otomatis dan diumumkan.
