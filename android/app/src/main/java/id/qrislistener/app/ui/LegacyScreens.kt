package id.qrislistener.app.ui

import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.background
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import id.qrislistener.app.MerchantApps
import id.qrislistener.app.Prefs
import id.qrislistener.app.api.ApiClient
import id.qrislistener.app.api.Discovery
import id.qrislistener.app.db.QueueDb
import id.qrislistener.app.health.HealthChecks
import id.qrislistener.app.work.WorkScheduler
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.URLDecoder

internal fun okColor(dark: Boolean) = if (dark) Color(0xFF4ADE80) else Color(0xFF15803D)
internal fun warnColor(dark: Boolean) = if (dark) Color(0xFFFBBF24) else Color(0xFFB45309)

@Composable
internal fun LegacySettingsTab(prefs: Prefs, onUnpair: () -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var speakPaid by remember { mutableStateOf(prefs.speakPaid) }
    var speakUnmatched by remember { mutableStateOf(prefs.speakUnmatched) }
    var enabledApps by remember { mutableStateOf(prefs.enabledApps) }
    var showUnpairDialog by remember { mutableStateOf(false) }

    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(
                "Pengaturan",
                style = MaterialTheme.typography.titleLarge,
                fontWeight = FontWeight.Bold
            )
            SwitchRow(
                label = "Bacakan pembayaran lunas",
                description = "HP mengucapkan nominal saat pembayaran cocok dengan tagihan.",
                checked = speakPaid,
                onToggle = { speakPaid = it; prefs.speakPaid = it }
            )
            SwitchRow(
                label = "Bacakan pembayaran belum cocok",
                description = "HP mengucapkan nominal yang belum cocok dengan tagihan mana pun.",
                checked = speakUnmatched,
                onToggle = { speakUnmatched = it; prefs.speakUnmatched = it }
            )
            Spacer(Modifier.height(6.dp))
            Text("Aplikasi merchant yang dipantau:", fontWeight = FontWeight.Bold)
            Text(
                "Hanya notifikasi dari aplikasi terpilih yang diteruskan ke server.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            MerchantApps.ALL.forEach { (pkg, label) ->
                Row(
                    Modifier
                        .fillMaxWidth()
                        .heightIn(min = 48.dp)
                        .toggleable(
                            value = pkg in enabledApps,
                            role = Role.Checkbox
                        ) { checked ->
                            enabledApps = if (checked) enabledApps + pkg else enabledApps - pkg
                            prefs.enabledApps = enabledApps
                        }
                        .padding(vertical = 4.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Checkbox(checked = pkg in enabledApps, onCheckedChange = null)
                    Spacer(Modifier.size(8.dp))
                    Text(label, style = MaterialTheme.typography.bodyLarge)
                }
            }
            Spacer(Modifier.height(6.dp))
            Text("Alamat server otomatis", fontWeight = FontWeight.Bold)
            var discoveryField by rememberSaveable { mutableStateOf(prefs.discoveryUrl ?: "") }
            var discoveryStatus by remember { mutableStateOf("") }
            var discoveryBusy by remember { mutableStateOf(false) }
            OutlinedTextField(
                value = discoveryField, onValueChange = { discoveryField = it },
                label = { Text("URL penemuan server") },
                supportingText = {
                    Text(
                        "Aplikasi mengambil alamat server terbaru dari URL ini, " +
                            "jadi tidak perlu pairing ulang bila alamat server berganti. " +
                            "\"Simpan\" hanya menyimpan alamat ini; \"Ambil alamat " +
                            "terbaru\" menyimpan lalu langsung mengambilnya sekarang."
                    )
                },
                keyboardOptions = KeyboardOptions(
                    keyboardType = KeyboardType.Uri,
                    capitalization = KeyboardCapitalization.None,
                    autoCorrectEnabled = false,
                    imeAction = ImeAction.Done
                ),
                modifier = Modifier.fillMaxWidth(), singleLine = true
            )
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(
                    onClick = {
                        prefs.discoveryUrl = discoveryField.trim().ifBlank { null }
                        discoveryStatus = "Tersimpan."
                    },
                    modifier = Modifier.heightIn(min = 48.dp)
                ) { Text("Simpan") }
                OutlinedButton(
                    enabled = !discoveryBusy,
                    onClick = {
                        discoveryBusy = true
                        scope.launch {
                            discoveryStatus = withContext(Dispatchers.IO) {
                                prefs.discoveryUrl = discoveryField.trim().ifBlank { null }
                                val result = Discovery.refresh(prefs, force = true)
                                when (result) {
                                    is Discovery.RefreshResult.Changed ->
                                        "Alamat diperbarui: ${prefs.api}"
                                    is Discovery.RefreshResult.Unchanged ->
                                        "Alamat sudah terbaru: ${prefs.api ?: "-"}"
                                    is Discovery.RefreshResult.Skipped ->
                                        "Isi URL penemuan dulu, lalu coba lagi."
                                    is Discovery.RefreshResult.Failed ->
                                        friendlyError(result.error)
                                }
                            }
                            discoveryBusy = false
                        }
                    },
                    modifier = Modifier.heightIn(min = 48.dp)
                ) {
                    if (discoveryBusy) {
                        CircularProgressIndicator(
                            modifier = Modifier.size(18.dp),
                            strokeWidth = 2.dp
                        )
                        Spacer(Modifier.size(6.dp))
                    }
                    Text("Ambil alamat terbaru")
                }
            }
            AnimatedVisibility(visible = discoveryStatus.isNotEmpty()) {
                Text(discoveryStatus, style = MaterialTheme.typography.bodyMedium)
            }
            Spacer(Modifier.height(6.dp))
            OutlinedButton(
                onClick = { showUnpairDialog = true },
                modifier = Modifier.heightIn(min = 48.dp)
            ) {
                Text(
                    "Putuskan perangkat ini",
                    color = MaterialTheme.colorScheme.error
                )
            }
        }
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
                    onUnpair()
                }) {
                    Text("Putuskan", color = MaterialTheme.colorScheme.error)
                }
            },
            dismissButton = {
                TextButton(onClick = { showUnpairDialog = false }) { Text("Batal") }
            }
        )
    }
}

@Composable
internal fun SwitchRow(
    label: String,
    description: String,
    checked: Boolean,
    onToggle: (Boolean) -> Unit,
) {
    Row(
        Modifier
            .fillMaxWidth()
            .heightIn(min = 48.dp)
            .toggleable(value = checked, role = Role.Switch, onValueChange = onToggle)
            .padding(vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(Modifier.weight(1f)) {
            Text(label, style = MaterialTheme.typography.bodyLarge)
            Text(
                description,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
        Switch(checked = checked, onCheckedChange = null)
    }
}

