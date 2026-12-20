package id.qrislistener.app.ui.setup

import android.content.Intent
import android.os.Build
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material3.Button
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import id.qrislistener.app.health.HealthChecks
import id.qrislistener.app.ui.components.SectionCard
import id.qrislistener.app.ui.components.StepBadge
import id.qrislistener.app.ui.status.SetupProgress
import id.qrislistener.app.ui.status.setupProgress
import id.qrislistener.app.ui.theme.LocalQrisTokens

/**
 * Daftar izin HP. Memegang pemeriksaan izin dan periksa ulang saat ON_RESUME.
 * compact = true: kartu dengan judul dan bilah kemajuan, hilang bila semua izin
 * selesai (pemeriksaan tetap jalan agar onProgress melaporkan izin yang dicabut).
 * compact = false: hanya baris izin, untuk layar Izin HP.
 */
/** Tiga pemeriksaan izin HP (akses notifikasi, baterai, izin notifikasi); periksa ulang saat ON_RESUME atau refreshKey berubah. */
@Composable
private fun rememberPermissionChecks(refreshKey: Int): Triple<Boolean, Boolean, Boolean> {
    val context = LocalContext.current
    var refresh by remember { mutableIntStateOf(0) }
    val access = remember(refresh, refreshKey) { HealthChecks.notificationAccessEnabled(context) }
    val battery = remember(refresh, refreshKey) { HealthChecks.batteryUnrestricted(context) }
    val notif = remember(refresh, refreshKey) { HealthChecks.notificationsEnabled(context) }

    // Periksa ulang otomatis saat pengguna kembali dari layar pengaturan.
    val activity = context as? ComponentActivity
    DisposableEffect(activity) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_RESUME) refresh++
        }
        activity?.lifecycle?.addObserver(observer)
        onDispose { activity?.lifecycle?.removeObserver(observer) }
    }
    return Triple(access, battery, notif)
}

@Composable
fun rememberSetupProgress(refreshKey: Int = 0): SetupProgress {
    val (access, battery, notif) = rememberPermissionChecks(refreshKey)
    return setupProgress(access, battery, notif)
}

/**
 * Daftar izin HP. Memegang pemeriksaan izin dan periksa ulang saat ON_RESUME.
 * compact = true: kartu dengan judul dan bilah kemajuan, hilang bila semua izin
 * selesai (pemeriksaan tetap jalan agar onProgress melaporkan izin yang dicabut).
 * compact = false: hanya baris izin, untuk layar Izin HP.
 */
@Composable
fun SetupChecklist(compact: Boolean, onProgress: (SetupProgress) -> Unit = {}, refreshKey: Int = 0) {
    val context = LocalContext.current
    val t = LocalQrisTokens.current
    val (access, battery, notif) = rememberPermissionChecks(refreshKey)
    val progress = setupProgress(access, battery, notif)
    val hasVendorAutostart = remember { HealthChecks.vendorAutostartCandidates().isNotEmpty() }
    var autostartNote by remember { mutableStateOf("") }

    LaunchedEffect(progress) { onProgress(progress) }

    if (compact && progress.complete) return

    val rows: @Composable () -> Unit = {
        Column(verticalArrangement = Arrangement.spacedBy(14.dp)) {
            PermissionRow(
                step = "1",
                title = "Akses notifikasi",
                why = "Wajib. Tanpa ini aplikasi tidak bisa membaca notifikasi pembayaran dari aplikasi merchant.",
                done = access,
                actionLabel = "Aktifkan",
                onAction = { HealthChecks.openNotificationAccessSettings(context) },
            )
            PermissionRow(
                step = "2",
                title = "Jalan di latar tanpa dibatasi baterai",
                why = "Agar Android tidak mematikan aplikasi di latar saat HP dibiarkan menyala di toko.",
                done = battery,
                actionLabel = "Aktifkan",
                onAction = { HealthChecks.requestBatteryUnrestricted(context) },
            )
            PermissionRow(
                step = "3",
                title = "Izin notifikasi aplikasi",
                why = "Agar aplikasi bisa menampilkan statusnya sendiri di panel notifikasi HP.",
                done = notif,
                actionLabel = "Aktifkan",
                onAction = {
                    runCatching {
                        context.startActivity(
                            Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS)
                                .putExtra(Settings.EXTRA_APP_PACKAGE, context.packageName)
                                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                        )
                    }
                },
            )
            if (hasVendorAutostart) {
                // Tidak bisa dideteksi, jadi tidak dihitung ke total 3.
                PermissionRow(
                    step = "4",
                    title = "Autostart ${Build.MANUFACTURER.replaceFirstChar { it.uppercase() }}",
                    why = "Agar aplikasi jalan lagi otomatis setelah HP restart. Aktifkan QRISTrack di daftar ini.",
                    done = false,
                    actionLabel = "Buka",
                    outlined = true,
                    onAction = {
                        val opened = HealthChecks.openVendorAutostartSettings(context)
                        autostartNote = if (opened) "" else
                            "Halaman autostart vendor tidak ditemukan di HP ini; " +
                                "yang dibuka adalah halaman detail aplikasi. Cari menu " +
                                "\"Autostart\" / \"Mulai otomatis\" di Pengaturan HP, " +
                                "lalu aktifkan QRISTrack."
                    },
                )
                if (autostartNote.isNotEmpty()) {
                    Text(autostartNote, fontSize = 14.sp, color = MaterialTheme.colorScheme.onSurface)
                }
            }
        }
    }

    if (!compact) {
        rows()
        return
    }
    SectionCard {
        Text("Selesaikan izin HP", fontSize = 16.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onSurface)
        Text("${progress.done} dari ${progress.total}", fontSize = 14.sp, color = t.ink2, modifier = Modifier.padding(top = 2.dp))
        LinearProgressIndicator(
            progress = { progress.done / 3f },
            modifier = Modifier.fillMaxWidth().padding(vertical = 12.dp),
            color = t.accent,
            trackColor = t.surface2,
        )
        rows()
    }
}

@Composable
private fun PermissionRow(
    step: String,
    title: String,
    why: String,
    done: Boolean,
    actionLabel: String,
    onAction: () -> Unit,
    outlined: Boolean = false,
) {
    val t = LocalQrisTokens.current
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.Top) {
        StepBadge(step, done)
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f).semantics(mergeDescendants = true) { stateDescription = if (done) "Selesai" else "Belum" }) {
            Text(title, fontSize = 16.sp, fontWeight = FontWeight.Medium, color = MaterialTheme.colorScheme.onSurface)
            Text(why, fontSize = 14.sp, color = t.ink2, modifier = Modifier.padding(top = 2.dp))
        }
        if (!done) {
            Spacer(Modifier.width(12.dp))
            val m = Modifier.heightIn(min = 48.dp).semantics { contentDescription = "$actionLabel $title" }
            if (outlined) {
                OutlinedButton(onAction, m, shape = MaterialTheme.shapes.small) { Text(actionLabel) }
            } else {
                Button(onAction, m, shape = MaterialTheme.shapes.small) { Text(actionLabel) }
            }
        }
    }
}
