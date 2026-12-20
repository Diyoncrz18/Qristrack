package id.qrislistener.app.ui.pairing

import android.net.Uri
import android.os.Build
import androidx.compose.animation.animateContentSize
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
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
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import id.qrislistener.app.Prefs
import id.qrislistener.app.R
import id.qrislistener.app.api.ApiClient
import id.qrislistener.app.api.Discovery
import id.qrislistener.app.ui.components.PrimaryButton
import id.qrislistener.app.ui.components.SecondaryButton
import id.qrislistener.app.ui.components.SectionCard
import id.qrislistener.app.ui.components.StepBadge
import id.qrislistener.app.ui.friendlyError
import id.qrislistener.app.ui.status.Tone
import id.qrislistener.app.ui.theme.LocalQrisTokens
import id.qrislistener.app.work.WorkScheduler
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.net.URLDecoder

internal data class PairInput(val code: String, val api: String?, val discovery: String? = null)

// Format kode pairing server: 8 karakter dari alfabet tanpa karakter yang
// mudah tertukar (tanpa I, O, 0, 1), lihat create_pair_code di server.
internal val PAIR_CODE_REGEX = Regex("^[ABCDEFGHJKLMNPQRSTUVWXYZ23456789]{8}$")

internal fun parsePairInput(raw: String): PairInput? {
    val text = raw.trim()
    if (!text.contains("://")) {
        // Teks polos hanya diterima bila persis berbentuk kode pairing.
        // QR pembayaran QRIS (string EMVCo) dan teks lain ditolak di sini
        // agar tidak mengisi field kode seolah-olah berhasil.
        val code = text.uppercase()
        return if (PAIR_CODE_REGEX.matches(code)) PairInput(code, null) else null
    }
    val uri = runCatching { Uri.parse(text) }.getOrNull() ?: return null
    if (uri.scheme !in setOf("qrislistener", "konekqr") || uri.host != "pair") return null
    val code = uri.getQueryParameter("code")?.trim()?.uppercase()
        ?.takeIf { PAIR_CODE_REGEX.matches(it) } ?: return null
    val api = uri.getQueryParameter("api")?.let { URLDecoder.decode(it, "UTF-8") }
    val discovery = uri.getQueryParameter("discovery")?.let { URLDecoder.decode(it, "UTF-8") }
    return PairInput(code, api, discovery)
}

private const val QR_UNKNOWN = "QR tidak dikenali sebagai kode pairing. " +
    "Pastikan QR berasal dari menu Perangkat di dashboard server Anda."

@Composable
fun PairingScreen(
    scannedText: String?,
    deepLink: Uri?,
    onConsumeScan: () -> Unit,
    onScan: () -> Unit,
    notice: String?,
    onPaired: (deviceName: String) -> Unit,
) {
    val context = LocalContext.current
    val prefs = remember { Prefs(context) }
    val t = LocalQrisTokens.current
    val onSurface = MaterialTheme.colorScheme.onSurface
    var serverUrl by rememberSaveable { mutableStateOf(prefs.api ?: "https://") }
    var discoveryUrl by rememberSaveable { mutableStateOf(prefs.discoveryUrl ?: "") }
    var code by rememberSaveable { mutableStateOf("") }
    var deviceName by rememberSaveable { mutableStateOf(Build.MODEL ?: "HP Kasir") }
    var advancedOpen by rememberSaveable { mutableStateOf(!prefs.discoveryUrl.isNullOrBlank()) }
    var problem by remember { mutableStateOf<PairProblem?>(null) }
    var errorText by remember { mutableStateOf<String?>(null) } // kartu BAD: jaringan atau QR tak dikenal
    var info by remember { mutableStateOf<String?>(null) }
    var busy by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()

    LaunchedEffect(Unit) {
        // Ikuti alamat server terbaru bila URL penemuan diatur.
        withContext(Dispatchers.IO) { runCatching { Discovery.refresh(prefs, force = true) } }
        prefs.api?.let { serverUrl = it }
    }

    LaunchedEffect(scannedText, deepLink) {
        val incoming = scannedText ?: deepLink?.toString()
        if (incoming != null) {
            val parsed = parsePairInput(incoming)
            if (parsed != null) {
                code = parsed.code
                parsed.api?.let { a -> serverUrl = a }
                parsed.discovery?.let { d -> discoveryUrl = d; advancedOpen = true }
                problem = null
                errorText = null
                info = "Kode pairing terisi dari QR. Periksa alamat server, lalu ketuk Hubungkan."
            } else {
                info = null
                errorText = QR_UNKNOWN
            }
            onConsumeScan()
        }
    }

    fun connect() {
        val parsed = parsePairInput(code)
        val finalCode = parsed?.code ?: code.trim()
        val finalApi = (parsed?.api ?: serverUrl).trim().trimEnd('/')
        val p = pairingProblem(finalCode, code, parsed != null, finalApi)
        problem = p
        errorText = null
        info = null
        if (p != null) return
        busy = true
        scope.launch {
            val result = withContext(Dispatchers.IO) {
                runCatching {
                    val api = ApiClient(context, prefs)
                    val r = api.pair(finalApi, finalCode, deviceName)
                    prefs.savePairing(finalApi, r.deviceId, deviceName, r.secret, r.config)
                    prefs.discoveryUrl = (parsed?.discovery ?: discoveryUrl).trim().ifBlank { null }
                    WorkScheduler.enqueueSend(context)
                    r.deviceId
                }
            }
            result.onSuccess { onPaired(deviceName) }
                .onFailure { e -> errorText = friendlyError(e) }
            busy = false
        }
    }

    Column(Modifier.fillMaxWidth().padding(16.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        if (notice != null) {
            SectionCard { Text(notice, fontSize = 14.sp, color = onSurface) }
        }
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Icon(painterResource(R.drawable.ic_logo), null, Modifier.size(28.dp), tint = Color.Unspecified)
            Text("QRISTrack", fontSize = 18.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onBackground)
        }
        Text("Hubungkan HP ini ke server", fontSize = 22.sp, fontWeight = FontWeight.SemiBold, color = onSurface)
        Text(
            "QRISTrack membaca notifikasi pembayaran dari aplikasi merchant pilihan Anda " +
                "dan meneruskannya ke server Anda sendiri. Tidak ada data lain yang dibaca.",
            fontSize = 14.sp, color = t.ink2,
        )
        Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
            listOf(
                "Di dashboard, buka menu Perangkat lalu buat kode pairing.",
                "Pindai QR yang muncul dengan tombol di bawah.",
                "Setelah terhubung, selesaikan 3 langkah izin HP.",
            ).forEachIndexed { i, s ->
                Row(verticalAlignment = Alignment.Top, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    StepBadge("${i + 1}", done = false)
                    Text(s, fontSize = 14.sp, color = onSurface, modifier = Modifier.weight(1f))
                }
            }
        }
        PrimaryButton("Pindai QR pairing", onScan, enabled = !busy, icon = painterResource(R.drawable.ic_scan))

        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            HorizontalDivider(Modifier.weight(1f), color = t.line)
            Text("atau isi manual", fontSize = 12.sp, color = t.ink2)
            HorizontalDivider(Modifier.weight(1f), color = t.line)
        }

        val serverErr = problem?.takeIf { it.field == PairField.SERVER }?.message
        val codeErr = problem?.takeIf { it.field == PairField.CODE }?.message
        OutlinedTextField(
            value = serverUrl,
            onValueChange = { serverUrl = it; if (problem?.field == PairField.SERVER) problem = null },
            label = { Text("Alamat server") },
            placeholder = { Text("https://qris.tokoanda.id") },
            isError = serverErr != null,
            supportingText = { Text(serverErr ?: "Contoh: https://qris.tokoanda.id") },
            keyboardOptions = KeyboardOptions(
                keyboardType = KeyboardType.Uri,
                capitalization = KeyboardCapitalization.None,
                autoCorrectEnabled = false,
                imeAction = ImeAction.Next,
            ),
            modifier = Modifier.fillMaxWidth(), singleLine = true,
        )
        OutlinedTextField(
            value = code,
            onValueChange = { input ->
                // Kode mentah selalu huruf besar; tautan pairing jangan diubah.
                code = if (input.contains("://")) input else input.uppercase()
                if (problem?.field == PairField.CODE) problem = null
            },
            label = { Text("Kode pairing") },
            textStyle = MaterialTheme.typography.bodyLarge.copy(fontFamily = FontFamily.Monospace),
            isError = codeErr != null,
            supportingText = { Text(codeErr ?: "8 karakter dari dashboard. Berlaku 15 menit, sekali pakai.") },
            keyboardOptions = KeyboardOptions(
                capitalization = KeyboardCapitalization.Characters,
                autoCorrectEnabled = false,
                imeAction = ImeAction.Next,
            ),
            modifier = Modifier.fillMaxWidth(), singleLine = true,
        )
        OutlinedTextField(
            value = deviceName, onValueChange = { deviceName = it },
            label = { Text("Nama perangkat") },
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
            modifier = Modifier.fillMaxWidth(), singleLine = true,
        )

        Column(Modifier.animateContentSize()) {
            Row(
                Modifier
                    .fillMaxWidth()
                    .heightIn(min = 48.dp)
                    .semantics { stateDescription = if (advancedOpen) "Terbuka" else "Tertutup" }
                    .clickable(role = Role.Button) { advancedOpen = !advancedOpen },
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text("Pengaturan lanjutan", Modifier.weight(1f), fontSize = 16.sp, color = onSurface)
                Spacer(Modifier.width(4.dp))
                Icon(
                    painterResource(R.drawable.ic_chevron_right), null,
                    Modifier.size(20.dp).rotate(if (advancedOpen) 90f else 0f), tint = t.ink2,
                )
            }
            if (advancedOpen) {
                OutlinedTextField(
                    value = discoveryUrl, onValueChange = { discoveryUrl = it },
                    label = { Text("URL penemuan server (opsional)") },
                    supportingText = {
                        Text(
                            "Bila diisi, aplikasi otomatis mengikuti alamat server " +
                                "terbaru dari URL ini (mis. saat URL tunnel berganti), " +
                                "tanpa perlu pairing ulang."
                        )
                    },
                    keyboardOptions = KeyboardOptions(
                        keyboardType = KeyboardType.Uri,
                        capitalization = KeyboardCapitalization.None,
                        autoCorrectEnabled = false,
                        imeAction = ImeAction.Done,
                    ),
                    modifier = Modifier.fillMaxWidth(), singleLine = true,
                )
            }
        }

        info?.let { Text(it, fontSize = 14.sp, color = onSurface) }
        errorText?.let {
            SectionCard(Modifier.semantics { liveRegion = LiveRegionMode.Polite }, tone = Tone.BAD) {
                Text(it, fontSize = 14.sp, color = onSurface)
            }
        }
        SecondaryButton("Hubungkan", ::connect, busy = busy)
    }
}
