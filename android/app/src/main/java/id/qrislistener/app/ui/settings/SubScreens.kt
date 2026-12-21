package id.qrislistener.app.ui.settings

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Checkbox
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import id.qrislistener.app.MerchantApps
import id.qrislistener.app.Prefs
import id.qrislistener.app.R
import id.qrislistener.app.api.Discovery
import id.qrislistener.app.ui.components.PrimaryButton
import id.qrislistener.app.ui.components.SectionCard
import id.qrislistener.app.ui.components.SecondaryButton
import id.qrislistener.app.ui.friendlyError
import id.qrislistener.app.ui.setup.SetupChecklist
import id.qrislistener.app.ui.theme.LocalQrisTokens
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

@Composable
private fun SubHeader(title: String, onBack: () -> Unit) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        IconButton(onClick = onBack, modifier = Modifier.size(48.dp)) {
            Icon(painterResource(R.drawable.ic_chevron_right), "Kembali", Modifier.rotate(180f))
        }
        Text(title, fontSize = 22.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onSurface)
    }
}

@Composable
fun MerchantAppsScreen(prefs: Prefs, onBack: () -> Unit) {
    val t = LocalQrisTokens.current
    var enabledApps by remember { mutableStateOf(prefs.enabledApps) }
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        SubHeader("Aplikasi merchant", onBack)
        Text("Hanya notifikasi dari aplikasi terpilih yang diteruskan ke server.", fontSize = 14.sp, color = t.ink2)
        SectionCard {
            MerchantApps.ALL.forEach { (pkg, label) ->
                val checked = pkg in enabledApps
                Row(
                    Modifier
                        .fillMaxWidth()
                        .heightIn(min = 48.dp)
                        .toggleable(value = checked, role = Role.Checkbox) { on ->
                            enabledApps = if (on) enabledApps + pkg else enabledApps - pkg
                            prefs.enabledApps = enabledApps
                        },
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Checkbox(checked = checked, onCheckedChange = null)
                    Spacer(Modifier.width(12.dp))
                    Text(label, fontSize = 16.sp, color = MaterialTheme.colorScheme.onSurface)
                }
            }
        }
    }
}

@Composable
fun PermissionsScreen(prefs: Prefs, onBack: () -> Unit) {
    var refreshKey by remember { mutableIntStateOf(0) }
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        SubHeader("Izin HP", onBack)
        SectionCard { SetupChecklist(compact = false, refreshKey = refreshKey) }
        BackgroundGuideCard(prefs)
        SecondaryButton("Periksa ulang", onClick = { refreshKey++ }, icon = painterResource(R.drawable.ic_refresh))
    }
}

@Composable
fun DiscoveryScreen(prefs: Prefs, onBack: () -> Unit) {
    val t = LocalQrisTokens.current
    val scope = rememberCoroutineScope()
    var field by rememberSaveable { mutableStateOf(prefs.discoveryUrl ?: "") }
    var status by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        SubHeader("Alamat server otomatis", onBack)
        Text(
            "Aplikasi mengambil alamat server terbaru dari URL ini, " +
                "jadi tidak perlu pairing ulang bila alamat server berganti. " +
                "\"Simpan\" hanya menyimpan alamat ini; \"Ambil alamat " +
                "terbaru\" menyimpan lalu langsung mengambilnya sekarang.",
            fontSize = 14.sp,
            color = t.ink2,
        )
        OutlinedTextField(
            value = field, onValueChange = { field = it },
            label = { Text("URL penemuan server") },
            keyboardOptions = KeyboardOptions(
                keyboardType = KeyboardType.Uri,
                capitalization = KeyboardCapitalization.None,
                autoCorrectEnabled = false,
                imeAction = ImeAction.Done,
            ),
            modifier = Modifier.fillMaxWidth(), singleLine = true,
        )
        PrimaryButton("Simpan", onClick = {
            prefs.discoveryUrl = field.trim().ifBlank { null }
            status = "Tersimpan."
        })
        SecondaryButton("Ambil alamat terbaru", busy = busy, onClick = {
            busy = true
            scope.launch {
                status = withContext(Dispatchers.IO) {
                    prefs.discoveryUrl = field.trim().ifBlank { null }
                    when (val result = Discovery.refresh(prefs, force = true)) {
                        is Discovery.RefreshResult.Changed -> "Alamat diperbarui: ${prefs.api}"
                        is Discovery.RefreshResult.Unchanged -> "Alamat sudah terbaru: ${prefs.api ?: "-"}"
                        is Discovery.RefreshResult.Skipped -> "Isi URL penemuan dulu, lalu coba lagi."
                        is Discovery.RefreshResult.Failed -> friendlyError(result.error)
                    }
                }
                busy = false
            }
        })
        AnimatedVisibility(visible = status.isNotEmpty()) {
            Text(status, fontSize = 14.sp, color = MaterialTheme.colorScheme.onSurface, modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
        }
    }
}
