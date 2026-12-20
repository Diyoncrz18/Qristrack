package id.qrislistener.app.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Button
import androidx.compose.material3.Icon
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.painter.Painter
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import id.qrislistener.app.R
import id.qrislistener.app.ui.status.Tone
import id.qrislistener.app.ui.theme.LocalQrisTokens
import id.qrislistener.app.ui.theme.bg
import id.qrislistener.app.ui.theme.ink

@Composable
fun SectionCard(
    modifier: Modifier = Modifier,
    tone: Tone? = null,
    content: @Composable ColumnScope.() -> Unit,
) {
    val t = LocalQrisTokens.current
    Surface(
        modifier = modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.medium,
        color = tone?.bg(t) ?: MaterialTheme.colorScheme.surface,
        border = BorderStroke(1.dp, tone?.ink(t)?.copy(alpha = 0.25f) ?: t.line),
    ) {
        Column(Modifier.padding(16.dp), content = content)
    }
}

@Composable
fun KeyValueRow(label: String, value: String, valueColor: Color? = null, leading: Painter? = null, fontFamily: FontFamily? = null) {
    val t = LocalQrisTokens.current
    Row(
        Modifier.fillMaxWidth().heightIn(min = 40.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (leading != null) {
            Icon(leading, null, Modifier.size(18.dp), tint = t.ink2)
            Spacer(Modifier.width(8.dp))
        }
        Text(label, color = t.ink2, fontSize = 14.sp)
        Spacer(Modifier.width(12.dp))
        Text(
            value,
            modifier = Modifier.weight(1f),
            color = valueColor ?: MaterialTheme.colorScheme.onSurface,
            fontSize = 14.sp,
            fontWeight = FontWeight.Medium,
            fontFamily = fontFamily,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            textAlign = TextAlign.End,
        )
    }
}

@Composable
fun ToneDot(tone: Tone) {
    val t = LocalQrisTokens.current
    // OK memakai aksen (titik hidup), bukan warna teks OK.
    val color = if (tone == Tone.OK) t.accent else tone.ink(t)
    Box(Modifier.size(10.dp).background(color, CircleShape))
}

@Composable
private fun ActionButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier,
    enabled: Boolean,
    busy: Boolean,
    icon: Painter?,
    minHeight: Dp,
    primary: Boolean,
) {
    val t = LocalQrisTokens.current
    val body: @Composable () -> Unit = {
        if (busy) {
            CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp, color = LocalContentColor.current)
        } else if (icon != null) {
            Icon(icon, null, Modifier.size(18.dp))
        }
        if (busy || icon != null) Spacer(Modifier.width(8.dp))
        Text(text, fontSize = 16.sp, fontWeight = FontWeight.Medium)
    }
    val m = modifier.fillMaxWidth().heightIn(min = minHeight)
    // busy menahan klik tanpa mengubah tampilan jadi "disabled" pudar.
    val tap = { if (!busy) onClick() }
    if (primary) {
        Button(tap, m, enabled = enabled, shape = MaterialTheme.shapes.small, content = { body() })
    } else {
        OutlinedButton(
            tap, m, enabled = enabled, shape = MaterialTheme.shapes.small,
            border = BorderStroke(1.dp, t.line),
            colors = ButtonDefaults.outlinedButtonColors(contentColor = MaterialTheme.colorScheme.onSurface),
            content = { body() },
        )
    }
}

@Composable
fun PrimaryButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    busy: Boolean = false,
    icon: Painter? = null,
) = ActionButton(text, onClick, modifier, enabled, busy, icon, 52.dp, primary = true)

@Composable
fun SecondaryButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    busy: Boolean = false,
    icon: Painter? = null,
) = ActionButton(text, onClick, modifier, enabled, busy, icon, 48.dp, primary = false)

@Composable
fun SwitchRow(label: String, description: String, checked: Boolean, onToggle: (Boolean) -> Unit) {
    val t = LocalQrisTokens.current
    Row(
        Modifier
            .fillMaxWidth()
            .heightIn(min = 56.dp)
            .toggleable(value = checked, role = Role.Switch, onValueChange = onToggle)
            .padding(vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f)) {
            Text(label, fontSize = 16.sp, color = MaterialTheme.colorScheme.onSurface)
            Text(description, fontSize = 12.sp, color = t.ink2)
        }
        Spacer(Modifier.width(12.dp))
        // onCheckedChange null: klik ditangani seluruh baris, bukan sakelar.
        Switch(
            checked = checked,
            onCheckedChange = null,
            colors = SwitchDefaults.colors(
                checkedTrackColor = t.accent,
                checkedThumbColor = Color.White,
                uncheckedTrackColor = t.surface2,
                uncheckedThumbColor = t.ink2,
                uncheckedBorderColor = t.line,
            ),
        )
    }
}

@Composable
fun NavRow(label: String, value: String?, onClick: () -> Unit) {
    val t = LocalQrisTokens.current
    Row(
        Modifier
            .fillMaxWidth()
            .heightIn(min = 52.dp)
            .clickable(role = Role.Button, onClick = onClick)
            .padding(vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(label, Modifier.weight(1f), fontSize = 16.sp, color = MaterialTheme.colorScheme.onSurface)
        if (value != null) {
            Text(
                value,
                modifier = Modifier.weight(1f, fill = false).padding(start = 12.dp),
                fontSize = 14.sp,
                color = t.ink2,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        }
        Spacer(Modifier.width(4.dp))
        Icon(painterResource(R.drawable.ic_chevron_right), null, Modifier.size(20.dp), tint = t.ink2)
    }
}

@Composable
fun StepBadge(text: String, done: Boolean) {
    val t = LocalQrisTokens.current
    Box(Modifier.size(24.dp).background(t.surface2, CircleShape), contentAlignment = Alignment.Center) {
        if (done) {
            Icon(painterResource(R.drawable.ic_check), null, Modifier.size(14.dp), tint = t.ok)
        } else {
            Text(text, fontSize = 12.sp, fontWeight = FontWeight.Medium, color = MaterialTheme.colorScheme.onSurface)
        }
    }
}

@Composable
fun AppHeader(deviceName: String?) {
    val t = LocalQrisTokens.current
    Row(
        Modifier.fillMaxWidth().windowInsetsPadding(WindowInsets.statusBars).padding(horizontal = 16.dp, vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Icon(painterResource(R.drawable.ic_logo), null, Modifier.size(28.dp), tint = Color.Unspecified)
        Column(Modifier.weight(1f)) {
            Text("QRISTrack", fontSize = 18.sp, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onBackground)
            if (deviceName != null) {
                Text(deviceName, fontSize = 12.sp, color = t.ink2, maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
        }
    }
}
