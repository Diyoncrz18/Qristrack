package id.qrislistener.app.ui.status

enum class Tone { OK, WARN, BAD }

data class Hero(val title: String, val body: String, val tone: Tone)

const val STALE_MS = 7 * 60 * 1000L

fun heroFor(
    accessOn: Boolean,
    keepAliveFailed: Boolean,
    frozenMin: Long,
    clockWrong: Boolean,
    lastOkAt: Long,
    now: Long,
    since: String,
): Hero = when {
    !accessOn -> Hero(
        "Perlu tindakan",
        "Akses notifikasi belum aktif, jadi pembayaran tidak akan terbaca. Aktifkan lewat daftar di bawah.",
        Tone.BAD
    )
    keepAliveFailed -> Hero(
        "Perlu tindakan",
        "Android tidak mengizinkan QRISTrack tetap berjalan, jadi pembayaran baru terbaca saat aplikasi dibuka. Izinkan QRISTrack berjalan di latar belakang di pengaturan baterai HP, lalu buka aplikasi ini lagi.",
        Tone.BAD
    )
    clockWrong -> Hero(
        "Perlu tindakan",
        "Jam HP tidak sinkron dengan server. Aktifkan waktu otomatis di pengaturan HP agar tanda tangan keamanan diterima.",
        Tone.WARN
    )
    lastOkAt <= 0L -> Hero(
        "Belum terbukti terhubung",
        "HP sudah terhubung, tetapi belum pernah berhasil menghubungi server. Ketuk \"Tes koneksi ke server\" untuk memastikan.",
        Tone.WARN
    )
    now - lastOkAt > STALE_MS -> Hero(
        "Koneksi bermasalah",
        "Server belum terjangkau sejak $since. Periksa internet HP dan alamat server.",
        Tone.WARN
    )
    frozenMin > 0 -> Hero(
        "Perlu tindakan",
        "HP sempat membekukan QRISTrack selama $frozenMin menit, jadi pembayaran terlambat terbaca. Buka Pengaturan, Izin HP, lalu ikuti panduan \"Supaya tetap jalan di latar\".",
        Tone.BAD
    )
    else -> Hero("Mendengarkan", "Siap membaca notifikasi pembayaran dan meneruskannya ke server.", Tone.OK)
}

data class SetupProgress(val done: Int, val total: Int) {
    val complete: Boolean get() = done == total
}

fun setupProgress(access: Boolean, battery: Boolean, notif: Boolean) =
    SetupProgress(listOf(access, battery, notif).count { it }, 3)

fun serverHost(url: String?): String {
    if (url == null) return "-"
    val host = runCatching { java.net.URI(url) }.getOrNull()?.takeIf { it.host != null }
        ?: return url
    return if (host.port != -1) "${host.host}:${host.port}" else host.host
}
