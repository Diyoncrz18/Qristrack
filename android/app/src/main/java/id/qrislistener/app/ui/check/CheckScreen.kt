package id.qrislistener.app.ui.check

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.Saver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.OffsetMapping
import androidx.compose.ui.text.input.TransformedText
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import id.qrislistener.app.Prefs
import id.qrislistener.app.R
import id.qrislistener.app.api.ApiClient
import id.qrislistener.app.ui.components.KeyValueRow
import id.qrislistener.app.ui.components.PrimaryButton
import id.qrislistener.app.ui.components.SectionCard
import id.qrislistener.app.ui.friendlyError
import id.qrislistener.app.ui.status.Tone
import id.qrislistener.app.ui.theme.LocalQrisTokens
import id.qrislistener.app.ui.theme.ink
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

private const val MAX_DIGITS = 12

class ThousandsTransformation : VisualTransformation {
    override fun filter(text: AnnotatedString): TransformedText {
        val n = text.length
        return TransformedText(
            AnnotatedString(groupThousands(text.text)),
            object : OffsetMapping {
                override fun originalToTransformed(offset: Int) = originalToTransformed(n, offset)
                override fun transformedToOriginal(offset: Int) = transformedToOriginal(n, offset)
            },
        )
    }
}

// Survives tab switches (SaveableStateProvider) and rotation; null is stored as "0".
private val ResultSaver = Saver<CheckResult?, List<String?>>(
    save = {
        when (it) {
            null -> listOf("0")
            is CheckResult.Found -> listOf("F", it.invoiceShort, it.statusLabel)
            CheckResult.NotFound -> listOf("N")
            is CheckResult.Failed -> listOf("X", it.message)
        }
    },
    restore = {
        when (it[0]) {
            "F" -> CheckResult.Found(it[1], it[2])
            "N" -> CheckResult.NotFound
            "X" -> CheckResult.Failed(it[1] ?: "")
            else -> null
        }
    },
)

@Composable
fun CheckScreen(prefs: Prefs, pendingCheckAmount: Long?, onConsumeCheckAmount: () -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val t = LocalQrisTokens.current
    val focus = LocalFocusManager.current
    var digits by rememberSaveable { mutableStateOf("") }
    var result by rememberSaveable(stateSaver = ResultSaver) { mutableStateOf<CheckResult?>(null) }
    var busy by remember { mutableStateOf(false) }

    // Nominal dari notifikasi "Pembayaran belum cocok" yang diketuk: isi kolom, lalu tandai terpakai.
    LaunchedEffect(pendingCheckAmount) {
        pendingCheckAmount?.let {
            digits = it.toString()
            result = null
            onConsumeCheckAmount()
        }
    }

    val canCheck = !busy && digits.isNotEmpty()
    val check = check@{
        if (!canCheck) return@check
        val requested = digits
        val amount = requested.toLongOrNull() ?: return@check
        // Done/button: close the keyboard so the result card below is not hidden behind it.
        focus.clearFocus()
        busy = true
        result = null
        scope.launch {
            val r = withContext(Dispatchers.IO) {
                runCatching {
                    val j = ApiClient(context, prefs).check(amount)
                    val p = j.optJSONObject("payment")
                    checkResultOf(
                        j.optBoolean("found"),
                        p?.optString("id")?.ifBlank { null },
                        p?.optString("status")?.ifBlank { null },
                    )
                }.getOrElse { CheckResult.Failed(friendlyError(it)) }
            }
            busy = false
            // Drop a late answer if the amount was edited meanwhile.
            if (digits == requested) result = r
        }
    }

    Text("Cek nominal", fontSize = 22.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onBackground)
    Text(
        "Cari pembayaran dengan nominal ini yang masuk ke server dalam 30 hari terakhir.",
        fontSize = 14.sp,
        color = t.ink2,
    )
    OutlinedTextField(
        value = digits,
        onValueChange = { v ->
            val d = v.filter { it.isDigit() }.take(MAX_DIGITS)
            if (d != digits) {
                digits = d
                result = null
            }
        },
        modifier = Modifier.fillMaxWidth().heightIn(min = 64.dp),
        label = { Text("Nominal") },
        prefix = { Text("Rp") },
        textStyle = TextStyle(fontSize = 28.sp, fontWeight = FontWeight.Bold),
        singleLine = true,
        visualTransformation = ThousandsTransformation(),
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number, imeAction = ImeAction.Done),
        keyboardActions = KeyboardActions(onDone = { check() }),
        shape = MaterialTheme.shapes.small,
    )
    PrimaryButton("Cek pembayaran", onClick = { check() }, enabled = canCheck, busy = busy)

    Column(Modifier.fillMaxWidth().semantics { liveRegion = LiveRegionMode.Polite }) {
        when (val r = result) {
            null -> {}
            is CheckResult.Found -> ResultCard(Tone.OK, R.drawable.ic_check, if (r.invoiceShort != null) "Ada, sudah diterima" else "Ada, pernah diterima") {
                if (r.invoiceShort != null) {
                    KeyValueRow("Tagihan", r.invoiceShort, fontFamily = FontFamily.Monospace)
                    if (r.statusLabel != null) StatusPill(r.statusLabel)
                } else {
                    Text("Belum terkait tagihan", fontSize = 14.sp, color = MaterialTheme.colorScheme.onSurface)
                }
            }
            CheckResult.NotFound -> SectionCard {
                Text("Tidak ditemukan dalam 30 hari terakhir", fontSize = 16.sp, fontWeight = FontWeight.Medium, color = MaterialTheme.colorScheme.onSurface)
            }
            is CheckResult.Failed -> ResultCard(Tone.BAD, R.drawable.ic_alert, r.message)
        }
    }

    Row(verticalAlignment = Alignment.Top) {
        Icon(painterResource(R.drawable.ic_info), null, Modifier.size(18.dp), tint = t.ink2)
        Spacer(Modifier.width(8.dp))
        Text(
            "Ketuk notifikasi \"Pembayaran belum cocok\" di HP untuk mengisi nominal ini otomatis.",
            fontSize = 12.sp,
            color = t.ink2,
        )
    }
}

@Composable
private fun ResultCard(tone: Tone, icon: Int, title: String, body: @Composable () -> Unit = {}) {
    val t = LocalQrisTokens.current
    SectionCard(tone = tone) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Icon(painterResource(icon), null, Modifier.size(20.dp), tint = tone.ink(t))
            Spacer(Modifier.width(8.dp))
            Text(title, fontSize = 16.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onSurface)
        }
        Spacer(Modifier.height(4.dp))
        body()
    }
}

@Composable
private fun StatusPill(label: String) {
    val t = LocalQrisTokens.current
    Row(Modifier.fillMaxWidth().padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        Text("Status", color = t.ink2, fontSize = 14.sp, modifier = Modifier.weight(1f))
        Surface(shape = CircleShape, color = t.surface2) {
            Text(label, Modifier.padding(horizontal = 10.dp, vertical = 4.dp), fontSize = 13.sp, fontWeight = FontWeight.Medium, color = MaterialTheme.colorScheme.onSurface)
        }
    }
}
