package id.qrislistener.app.ui.settings

import android.os.Build
import android.os.SystemClock
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import id.qrislistener.app.Prefs
import id.qrislistener.app.health.HealthChecks
import id.qrislistener.app.health.isTranssionBrand
import id.qrislistener.app.listener.BgTestResult
import id.qrislistener.app.listener.aliveTickFresh
import id.qrislistener.app.listener.awakeEnough
import id.qrislistener.app.listener.bgTestResult
import id.qrislistener.app.ui.components.PrimaryButton
import id.qrislistener.app.ui.components.SecondaryButton
import id.qrislistener.app.ui.components.SectionCard
import id.qrislistener.app.ui.theme.LocalQrisTokens
import kotlinx.coroutines.delay

@Composable
fun BackgroundGuideCard(prefs: Prefs) {
    val t = LocalQrisTokens.current
    val context = LocalContext.current
    val body = MaterialTheme.colorScheme.onSurface
    var now by remember { mutableLongStateOf(System.currentTimeMillis()) }
    var fresh by remember { mutableStateOf(false) }

    // Satu-satunya tempat bgTestPassedAt ditulis, sekali per putaran tes.
    fun evaluate() {
        now = System.currentTimeMillis()
        // Baca kesegaran dulu, baru nilai beku: detak menulis beku sebelum baseline baru.
        fresh = aliveTickFresh(prefs.aliveTickUptime, SystemClock.uptimeMillis())
        val r = bgTestResult(prefs.bgTestStartedAt, now, prefs.lastFrozenAt, prefs.lastFrozenGapMs)
        if (r is BgTestResult.Passed && fresh && awakeEnough(prefs.bgTestStartUptime, SystemClock.uptimeMillis()) && prefs.bgTestPassedAt < prefs.bgTestStartedAt) prefs.bgTestPassedAt = now
    }
    fun start() {
        prefs.bgTestStartedAt = System.currentTimeMillis()
        prefs.bgTestStartUptime = SystemClock.uptimeMillis()
        evaluate()
    }
    // Evaluasi pertama setelah 3 detik, lalu tiap 10 detik.
    LaunchedEffect(Unit) {
        delay(3_000)
        while (true) {
            evaluate()
            delay(10_000)
        }
    }

    SectionCard {
        Text("Supaya tetap jalan di latar", fontSize = 16.sp, fontWeight = FontWeight.SemiBold, color = body)
        Spacer(Modifier.height(8.dp))
        if (isTranssionBrand(Build.MANUFACTURER, Build.BRAND)) {
            Text(
                "HP Infinix, Tecno, dan itel membekukan aplikasi di latar untuk menghemat baterai, " +
                    "sehingga pembayaran baru terbaca saat QRISTrack dibuka. " +
                    "Atur sekali langkah berikut (nama menu bisa sedikit berbeda):",
                fontSize = 14.sp, color = body,
            )
            Spacer(Modifier.height(8.dp))
            Text("1. Pengaturan > Battery Lab > Battery Saving Settings: matikan \"Power Saving Management For Apps\", atau keluarkan QRISTrack dari daftarnya.", fontSize = 14.sp, color = body)
            Spacer(Modifier.height(8.dp))
            Text("2. Info aplikasi QRISTrack > Baterai: pilih \"Tidak dibatasi\" (Unrestricted) dan izinkan aktivitas latar belakang.", fontSize = 14.sp, color = body)
            Spacer(Modifier.height(8.dp))
            SecondaryButton("Buka info aplikasi", onClick = { HealthChecks.openAppDetails(context) })
            Spacer(Modifier.height(8.dp))
            Text("3. Phone Master > Toolbox > Auto-start management: izinkan QRISTrack berjalan di latar belakang.", fontSize = 14.sp, color = body)
            Spacer(Modifier.height(8.dp))
            SecondaryButton("Buka Phone Master", onClick = { HealthChecks.openVendorAutostartSettings(context) })
            Spacer(Modifier.height(8.dp))
            Text("4. Buka daftar aplikasi terbaru, kunci QRISTrack (ikon gembok).", fontSize = 14.sp, color = body)
            Spacer(Modifier.height(8.dp))
            Text("5. Phone Master: matikan \"Screen off push block\", \"Screen off sleep\", dan Battery Saver. Jangan aktifkan Power Marathon.", fontSize = 14.sp, color = body)
        } else {
            Text("Pastikan QRISTrack tidak dibatasi baterai dan diizinkan mulai otomatis.", fontSize = 14.sp, color = body)
        }
        Spacer(Modifier.height(16.dp))

        val result = bgTestResult(prefs.bgTestStartedAt, now, prefs.lastFrozenAt, prefs.lastFrozenGapMs)
        val awake = awakeEnough(prefs.bgTestStartUptime, SystemClock.uptimeMillis())
        Column(Modifier.fillMaxWidth().semantics { liveRegion = LiveRegionMode.Polite }) {
            when (result) {
                BgTestResult.Idle -> Text(
                    "Tes ini memastikan HP tidak membekukan QRISTrack. Setelah mulai, buka aplikasi lain dan " +
                        "pakai HP seperti biasa dengan layar menyala selama 5 menit, lalu buka QRISTrack lagi.",
                    fontSize = 14.sp, color = body,
                )
                is BgTestResult.Running -> Text(
                    "Tes berjalan. Kembali setelah ${(result.remainingMs + 59_999) / 60_000} menit lagi.",
                    fontSize = 14.sp, color = body,
                )
                // Tahan "Lolos" sampai detak listener terbaru; pembekuan bisa baru dicatat setelah proses bangun.
                BgTestResult.Passed -> if (!fresh) {
                    Text("Memeriksa hasil tes... Bila tidak berubah dalam 1 menit, pastikan akses notifikasi aktif, lalu ulangi tes.", fontSize = 14.sp, color = t.ink2)
                } else if (!awake) {
                    Text("Belum pasti: HP tertidur selama tes, jadi pembekuan tidak terukur. Ulangi dengan layar tetap menyala.", fontSize = 14.sp, color = t.ink2)
                } else Text("Lolos: QRISTrack tetap berjalan selama 5 menit di latar.", fontSize = 14.sp, color = t.ok)
                is BgTestResult.Failed -> Text(
                    "Gagal: HP membekukan QRISTrack selama ${result.gapMin} menit. Periksa lagi langkah di atas, lalu ulangi tes.",
                    fontSize = 14.sp, color = t.bad,
                )
            }
        }
        Spacer(Modifier.height(12.dp))
        when (result) {
            BgTestResult.Idle -> PrimaryButton("Mulai tes 5 menit", onClick = ::start)
            is BgTestResult.Running -> SecondaryButton("Batalkan tes", onClick = { prefs.bgTestStartedAt = 0; prefs.bgTestStartUptime = 0; evaluate() })
            else -> SecondaryButton("Ulangi tes", onClick = ::start)
        }
    }
}
