package id.qrislistener.app.ui

import id.qrislistener.app.api.ApiException
import java.text.NumberFormat
import java.util.Locale

internal fun formatTime(ms: Long): String {
    if (ms <= 0) return "-"
    val fmt = java.text.SimpleDateFormat("d MMM yyyy HH:mm", Locale("id", "ID"))
    return fmt.format(java.util.Date(ms))
}

internal fun relativeTime(ms: Long): String {
    if (ms <= 0) return "-"
    val diffMin = (System.currentTimeMillis() - ms) / 60_000
    return when {
        diffMin < 1 -> "baru saja"
        diffMin < 60 -> "$diffMin menit lalu"
        diffMin < 24 * 60 -> "${diffMin / 60} jam lalu"
        else -> "${diffMin / (24 * 60)} hari lalu"
    }
}

internal fun formatRupiah(amount: Long): String =
    "Rp" + NumberFormat.getInstance(Locale("id", "ID")).format(amount)

internal fun statusLabel(status: String): String = when (status) {
    "paid" -> "Lunas"
    "pending" -> "Menunggu pembayaran"
    "expired" -> "Kedaluwarsa"
    "cancelled", "canceled" -> "Dibatalkan"
    else -> status
}

/** Ubah kesalahan teknis menjadi kalimat yang bisa ditindaklanjuti pengguna. */
internal fun friendlyError(e: Throwable): String = when (e) {
    is ApiException -> {
        val msg = e.message
        when {
            e.code == "pair_code_invalid" ->
                "Kode pairing salah, sudah dipakai, atau kedaluwarsa. " +
                    "Buat kode baru di dashboard lalu coba lagi."
            e.code == "signature_invalid" ->
                "Tanda tangan keamanan ditolak server. Periksa jam HP " +
                    "(aktifkan waktu otomatis), atau hubungkan ulang perangkat."
            e.status == 401 || e.status == 403 ->
                "Server menolak akses perangkat ini. Mungkin perangkat " +
                    "dicabut dari dashboard, hubungkan ulang bila perlu."
            e.status >= 500 ->
                "Server sedang bermasalah. Coba lagi beberapa saat."
            !msg.isNullOrBlank() && !msg.startsWith("HTTP") -> msg
            else -> "Permintaan gagal (HTTP ${e.status}). Coba lagi."
        }
    }
    is java.net.UnknownHostException ->
        "Alamat server tidak ditemukan. Periksa alamat server dan koneksi internet."
    is java.net.ConnectException ->
        "Tidak bisa menjangkau server. Periksa koneksi internet HP."
    is java.net.SocketTimeoutException ->
        "Server terlalu lama merespons. Periksa koneksi internet HP, lalu coba lagi."
    is javax.net.ssl.SSLException ->
        "Koneksi aman (HTTPS) gagal. Periksa alamat server."
    else -> e.message?.takeIf { it.isNotBlank() }
        ?: "Terjadi kesalahan. Coba lagi."
}
