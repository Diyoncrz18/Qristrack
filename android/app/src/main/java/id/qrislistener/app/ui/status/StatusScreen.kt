package id.qrislistener.app.ui.status

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import id.qrislistener.app.Prefs
import id.qrislistener.app.R
import id.qrislistener.app.api.ApiClient
import id.qrislistener.app.db.QueueDb
import id.qrislistener.app.health.HealthChecks
import id.qrislistener.app.listener.recentFrozenMinutes
import id.qrislistener.app.ui.SubScreen
import id.qrislistener.app.ui.components.KeyValueRow
import id.qrislistener.app.ui.components.NavRow
import id.qrislistener.app.ui.components.SecondaryButton
import id.qrislistener.app.ui.components.SectionCard
import id.qrislistener.app.ui.components.ToneDot
import id.qrislistener.app.ui.relativeTime
import id.qrislistener.app.ui.friendlyError
import id.qrislistener.app.ui.setup.SetupChecklist
import id.qrislistener.app.ui.theme.LocalQrisTokens
import id.qrislistener.app.ui.theme.ink
import id.qrislistener.app.work.WorkScheduler
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject

@Composable
fun StatusScreen(prefs: Prefs, onOpen: (SubScreen) -> Unit) {
    val context = LocalContext.current
    val t = LocalQrisTokens.current
    val scope = rememberCoroutineScope()
    var queueCount by remember { mutableStateOf(0) }
    var lastOkAt by remember { mutableStateOf(prefs.lastOkAt) }
    var lastNotificationAt by remember { mutableStateOf(prefs.lastNotificationAt) }
    var clockWrong by remember { mutableStateOf(prefs.clockWrong) }
    var dropped by remember { mutableStateOf(prefs.dropped) }
    var server by remember { mutableStateOf(prefs.api) }
    var accessOn by remember { mutableStateOf(HealthChecks.notificationAccessEnabled(context)) }
    var keepAliveFailed by remember { mutableStateOf(prefs.foregroundFailedAt > 0) }
    var frozenMin by remember {
        mutableStateOf(recentFrozenMinutes(prefs.lastFrozenAt, prefs.lastFrozenGapMs, System.currentTimeMillis(), prefs.bgTestPassedAt))
    }
    var progress by remember {
        mutableStateOf(
            setupProgress(
                accessOn,
                HealthChecks.batteryUnrestricted(context),
                HealthChecks.notificationsEnabled(context),
            )
        )
    }
    var heartbeatBusy by remember { mutableStateOf(false) }
    var heartbeatResult by remember { mutableStateOf("") }
    var queueNote by remember { mutableStateOf("") }
    // Tick waktu yang diperbarui polling: memaksa hero & teks relatif
    // dihitung ulang tiap 10 detik walau nilai lain tidak berubah.
    var nowTick by remember { mutableStateOf(System.currentTimeMillis()) }

    LaunchedEffect(Unit) {
        while (true) {
            queueCount = withContext(Dispatchers.IO) { QueueDb.get(context).dao().pendingCount() }
            lastOkAt = prefs.lastOkAt
            lastNotificationAt = prefs.lastNotificationAt
            clockWrong = prefs.clockWrong
            dropped = prefs.dropped
            server = prefs.api
            accessOn = HealthChecks.notificationAccessEnabled(context)
            keepAliveFailed = prefs.foregroundFailedAt > 0
            nowTick = System.currentTimeMillis()
            frozenMin = recentFrozenMinutes(prefs.lastFrozenAt, prefs.lastFrozenGapMs, nowTick, prefs.bgTestPassedAt)
            delay(10_000)
        }
    }

    val hero = heroFor(accessOn, keepAliveFailed, frozenMin, clockWrong, lastOkAt, nowTick, relativeTime(lastOkAt))
    val onSurface = MaterialTheme.colorScheme.onSurface

    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        SectionCard(
            modifier = Modifier.semantics(mergeDescendants = true) {},
            tone = hero.tone.takeIf { it != Tone.OK },
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                if (hero.tone == Tone.OK) {
                    ToneDot(Tone.OK)
                } else {
                    Icon(painterResource(R.drawable.ic_alert), null, Modifier.size(20.dp), tint = hero.tone.ink(t))
                }
                Spacer(Modifier.width(10.dp))
                Text(
                    hero.title,
                    fontSize = 22.sp,
                    fontWeight = FontWeight.SemiBold,
                    color = if (hero.tone == Tone.OK) onSurface else hero.tone.ink(t),
                )
            }
            Text(hero.body, fontSize = 14.sp, color = onSurface, modifier = Modifier.padding(top = 8.dp))
        }

        SetupChecklist(compact = true, onProgress = {
            progress = it
            accessOn = HealthChecks.notificationAccessEnabled(context)
        })

        if (queueCount > 0 || dropped > 0) {
            SectionCard {
                if (queueCount > 0) {
                    Text("$queueCount notifikasi belum terkirim", fontSize = 16.sp, fontWeight = FontWeight.SemiBold, color = onSurface)
                    Text("Terkirim otomatis begitu internet tersedia.", fontSize = 14.sp, color = t.ink2, modifier = Modifier.padding(top = 2.dp, bottom = 12.dp))
                    SecondaryButton("Kirim sekarang", onClick = {
                        WorkScheduler.enqueueSend(context)
                        queueNote = "Perintah kirim antrean dijalankan. Antrean terkirim begitu ada koneksi internet."
                    }, icon = painterResource(R.drawable.ic_send))
                    if (queueNote.isNotEmpty()) {
                        Text(queueNote, fontSize = 14.sp, color = onSurface, modifier = Modifier.padding(top = 8.dp))
                    }
                }
                if (dropped > 0) {
                    Text(
                        "Perhatian: $dropped notifikasi terbuang karena antrean penuh. Periksa koneksi internet HP.",
                        fontSize = 14.sp,
                        fontWeight = FontWeight.Medium,
                        color = t.warn,
                        modifier = Modifier.padding(top = if (queueCount > 0) 12.dp else 0.dp),
                    )
                }
            }
        }

        SectionCard {
            Text("Ringkasan", fontSize = 16.sp, fontWeight = FontWeight.SemiBold, color = onSurface)
            KeyValueRow("Kontak server terakhir", relativeTime(lastOkAt))
            KeyValueRow("Pembayaran terakhir", if (lastNotificationAt > 0) relativeTime(lastNotificationAt) else "belum ada")
            if (queueCount == 0) KeyValueRow("Antrean", "Semua terkirim", valueColor = t.ok)
            else KeyValueRow("Antrean", "$queueCount menunggu")
            KeyValueRow("Server", serverHost(server))
            if (progress.complete) {
                NavRow("Izin HP lengkap", "3 dari 3 langkah selesai", onClick = { onOpen(SubScreen.PERMISSIONS) })
            }
        }

        SecondaryButton(
            "Tes koneksi ke server",
            busy = heartbeatBusy,
            onClick = {
                heartbeatBusy = true
                heartbeatResult = ""
                scope.launch {
                    heartbeatResult = withContext(Dispatchers.IO) {
                        runCatching {
                            ApiClient(context, prefs).heartbeat(JSONObject().put("appVersion", ApiClient.APP_VERSION))
                            lastOkAt = prefs.lastOkAt
                            "Koneksi OK. Server merespons."
                        }.getOrElse { friendlyError(it) }
                    }
                    heartbeatBusy = false
                }
            },
        )
        if (heartbeatResult.isNotEmpty()) Text(heartbeatResult, fontSize = 14.sp, color = onSurface, modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
    }
}
