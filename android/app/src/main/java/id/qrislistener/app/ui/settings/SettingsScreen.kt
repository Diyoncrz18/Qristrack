package id.qrislistener.app.ui.settings

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import id.qrislistener.app.MerchantApps
import id.qrislistener.app.Prefs
import id.qrislistener.app.R
import id.qrislistener.app.api.ApiClient
import id.qrislistener.app.ui.SubScreen
import id.qrislistener.app.ui.components.KeyValueRow
import id.qrislistener.app.ui.components.NavRow
import id.qrislistener.app.ui.components.SectionCard
import id.qrislistener.app.ui.components.SwitchRow
import id.qrislistener.app.ui.setup.rememberSetupProgress
import id.qrislistener.app.ui.status.serverHost
import id.qrislistener.app.ui.theme.LocalQrisTokens
import id.qrislistener.app.work.WorkScheduler

@Composable
fun SettingsScreen(prefs: Prefs, onOpen: (SubScreen) -> Unit, onUnpaired: () -> Unit) {
    val context = LocalContext.current
    val t = LocalQrisTokens.current
    var speakPaid by remember { mutableStateOf(prefs.speakPaid) }
    var speakUnmatched by remember { mutableStateOf(prefs.speakUnmatched) }
    var showUnpairDialog by remember { mutableStateOf(false) }
    val progress = rememberSetupProgress()
    val enabled = prefs.enabledApps
    val merchantNames = MerchantApps.ALL.filter { it.first in enabled }.joinToString(", ") { it.second }

    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Pengaturan", fontSize = 22.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onSurface)

        Group("Suara") {
            SwitchRow(
                label = "Bacakan pembayaran lunas",
                description = "Ucapkan nominal saat pembayaran cocok dengan tagihan.",
                checked = speakPaid,
                onToggle = { speakPaid = it; prefs.speakPaid = it },
            )
            HorizontalDivider(color = t.line)
            SwitchRow(
                label = "Bacakan pembayaran belum cocok",
                description = "Ucapkan nominal yang belum cocok dengan tagihan mana pun.",
                checked = speakUnmatched,
                onToggle = { speakUnmatched = it; prefs.speakUnmatched = it },
            )
        }
        Group("Pemantauan") {
            NavRow(
                "Aplikasi merchant",
                merchantNames.ifEmpty { "Belum ada yang dipilih" },
                valueColor = if (merchantNames.isEmpty()) t.warn else null,
            ) { onOpen(SubScreen.MERCHANT_APPS) }
            HorizontalDivider(color = t.line)
            NavRow("Izin HP", "${progress.done} dari ${progress.total} selesai") { onOpen(SubScreen.PERMISSIONS) }
        }
        Group("Server") {
            KeyValueRow("Alamat server", serverHost(prefs.api))
            HorizontalDivider(color = t.line)
            NavRow("Alamat server otomatis", if (prefs.discoveryUrl != null) "Aktif" else "Belum diatur") {
                onOpen(SubScreen.DISCOVERY)
            }
        }
        Group("Perangkat") {
            KeyValueRow("Nama perangkat", prefs.deviceName ?: "-")
            HorizontalDivider(color = t.line)
            KeyValueRow("Versi aplikasi", ApiClient.APP_VERSION)
        }

        OutlinedButton(
            onClick = { showUnpairDialog = true },
            modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
            shape = MaterialTheme.shapes.small,
            border = BorderStroke(1.dp, t.bad),
            colors = ButtonDefaults.outlinedButtonColors(contentColor = t.bad),
        ) {
            Icon(painterResource(R.drawable.ic_logout), null, Modifier.size(18.dp))
            Spacer(Modifier.width(8.dp))
            Text("Putuskan perangkat ini", fontSize = 16.sp, fontWeight = FontWeight.Medium)
        }
        Text(
            "HP berhenti meneruskan notifikasi pembayaran. Untuk menghubungkan lagi perlu kode pairing baru dari dashboard.",
            fontSize = 14.sp,
            color = t.ink2,
        )
    }

    if (showUnpairDialog) {
        AlertDialog(
            onDismissRequest = { showUnpairDialog = false },
            title = { Text("Putuskan \"${prefs.deviceName ?: "perangkat ini"}\"?") },
            text = {
                Text(
                    "HP ini berhenti meneruskan notifikasi pembayaran ke server " +
                        "dan data pairing di HP dihapus. Pembayaran yang masuk " +
                        "setelah ini tidak akan terdeteksi sampai HP dihubungkan " +
                        "lagi dengan kode pairing baru dari dashboard."
                )
            },
            confirmButton = {
                TextButton(onClick = {
                    showUnpairDialog = false
                    prefs.wipe()
                    WorkScheduler.cancelSend(context)
                    onUnpaired()
                }) { Text("Putuskan", color = t.bad) }
            },
            dismissButton = { TextButton(onClick = { showUnpairDialog = false }) { Text("Batal") } },
        )
    }
}

@Composable
private fun Group(title: String, content: @Composable () -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text(title, fontSize = 14.sp, color = LocalQrisTokens.current.ink2)
        SectionCard { content() }
    }
}
