package id.qrislistener.app.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import id.qrislistener.app.ui.status.Tone

// Peran warna di luar yang dikenal ColorScheme Material. Nilai sama dengan :root di server/templates.py.
data class QrisTokens(
    val ink2: Color,
    val line: Color,
    val surface2: Color,
    val ok: Color,
    val okBg: Color,
    val warn: Color,
    val warnBg: Color,
    val bad: Color,
    val badBg: Color,
    val accent: Color,
)

private val LightTokens = QrisTokens(
    ink2 = Color(0xFF737373),
    line = Color(0xFFE5E5E5),
    surface2 = Color(0xFFF0F0F0),
    ok = Color(0xFF15803D),
    okBg = Color(0xFFF0FDF4),
    warn = Color(0xFFC2410C),
    warnBg = Color(0xFFFFF7ED),
    bad = Color(0xFFB91C1C),
    badBg = Color(0xFFFEF2F2),
    accent = Color(0xFF16A34A),
)

private val DarkTokens = QrisTokens(
    ink2 = Color(0xFFA1A1A1),
    line = Color(0xFF2A2A2A),
    surface2 = Color(0xFF262626),
    ok = Color(0xFF4ADE80),
    okBg = Color(0xFF4ADE80).copy(alpha = 0.12f),
    warn = Color(0xFFFB923C),
    warnBg = Color(0xFFFB923C).copy(alpha = 0.12f),
    bad = Color(0xFFFB7185),
    badBg = Color(0xFFFB7185).copy(alpha = 0.12f),
    accent = Color(0xFF4ADE80),
)

val LocalQrisTokens = staticCompositionLocalOf { LightTokens }

fun Tone.ink(t: QrisTokens): Color = when (this) {
    Tone.OK -> t.ok
    Tone.WARN -> t.warn
    Tone.BAD -> t.bad
}

fun Tone.bg(t: QrisTokens): Color = when (this) {
    Tone.OK -> t.okBg
    Tone.WARN -> t.warnBg
    Tone.BAD -> t.badBg
}

private val LightScheme = lightColorScheme(
    primary = Color(0xFF171717),
    onPrimary = Color(0xFFFFFFFF),
    background = Color(0xFFFAFAFA),
    surface = Color(0xFFFFFFFF),
    onBackground = Color(0xFF0A0A0A),
    onSurface = Color(0xFF0A0A0A),
    outline = LightTokens.line,
    outlineVariant = LightTokens.line,
    surfaceContainerHighest = Color(0xFFFFFFFF),
    surfaceVariant = Color(0xFFFFFFFF),
    onSurfaceVariant = LightTokens.ink2,
    surfaceContainerLowest = Color(0xFFFFFFFF),
    surfaceContainerLow = Color(0xFFFFFFFF),
    surfaceContainer = Color(0xFFFFFFFF),
    surfaceContainerHigh = Color(0xFFFFFFFF),
    surfaceDim = Color(0xFFFFFFFF),
    surfaceBright = Color(0xFFFFFFFF),
    surfaceTint = Color(0xFF171717),
    primaryContainer = LightTokens.surface2,
    onPrimaryContainer = Color(0xFF0A0A0A),
    secondary = Color(0xFF171717),
    onSecondary = Color(0xFFFFFFFF),
    secondaryContainer = LightTokens.surface2,
    onSecondaryContainer = Color(0xFF0A0A0A),
    tertiary = Color(0xFF171717),
    onTertiary = Color(0xFFFFFFFF),
    tertiaryContainer = LightTokens.surface2,
    onTertiaryContainer = Color(0xFF0A0A0A),
    inverseSurface = Color(0xFF171717),
    inverseOnSurface = Color(0xFFFAFAFA),
    inversePrimary = Color(0xFFE5E5E5),
    error = LightTokens.bad,
    errorContainer = LightTokens.badBg,
    onErrorContainer = LightTokens.bad,
)

private val DarkScheme = darkColorScheme(
    primary = Color(0xFFE5E5E5),
    onPrimary = Color(0xFF171717),
    background = Color(0xFF171717),
    surface = Color(0xFF0A0A0A),
    onBackground = Color(0xFFFAFAFA),
    onSurface = Color(0xFFFAFAFA),
    outline = DarkTokens.line,
    outlineVariant = DarkTokens.line,
    surfaceContainerHighest = Color(0xFF0A0A0A),
    surfaceVariant = DarkTokens.surface2,
    onSurfaceVariant = DarkTokens.ink2,
    surfaceContainerLowest = Color(0xFF0A0A0A),
    surfaceContainerLow = Color(0xFF0A0A0A),
    surfaceContainer = Color(0xFF0A0A0A),
    surfaceContainerHigh = Color(0xFF0A0A0A),
    surfaceDim = Color(0xFF0A0A0A),
    surfaceBright = Color(0xFF0A0A0A),
    surfaceTint = Color(0xFFE5E5E5),
    primaryContainer = DarkTokens.surface2,
    onPrimaryContainer = Color(0xFFFAFAFA),
    secondary = Color(0xFFE5E5E5),
    onSecondary = Color(0xFF171717),
    secondaryContainer = DarkTokens.surface2,
    onSecondaryContainer = Color(0xFFFAFAFA),
    tertiary = Color(0xFFE5E5E5),
    onTertiary = Color(0xFF171717),
    tertiaryContainer = DarkTokens.surface2,
    onTertiaryContainer = Color(0xFFFAFAFA),
    inverseSurface = Color(0xFFE5E5E5),
    inverseOnSurface = Color(0xFF171717),
    inversePrimary = Color(0xFF171717),
    error = DarkTokens.bad,
    errorContainer = DarkTokens.badBg,
    onErrorContainer = DarkTokens.bad,
)

@Composable
fun QrisTheme(content: @Composable () -> Unit) {
    val dark = isSystemInDarkTheme()
    CompositionLocalProvider(LocalQrisTokens provides if (dark) DarkTokens else LightTokens) {
        MaterialTheme(
            colorScheme = if (dark) DarkScheme else LightScheme,
            shapes = Shapes(small = RoundedCornerShape(8.dp), medium = RoundedCornerShape(14.dp)),
            content = content,
        )
    }
}
