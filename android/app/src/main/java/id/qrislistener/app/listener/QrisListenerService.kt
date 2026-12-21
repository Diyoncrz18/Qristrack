package id.qrislistener.app.listener

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.SystemClock
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import android.view.View
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.RemoteViews
import android.widget.TextView
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import id.qrislistener.app.BuildConfig
import id.qrislistener.app.MainActivity
import id.qrislistener.app.MerchantApps
import id.qrislistener.app.R
import id.qrislistener.app.Prefs
import id.qrislistener.app.api.ApiClient
import id.qrislistener.app.api.Discovery
import id.qrislistener.app.db.QueuedEvent
import id.qrislistener.app.db.QueueDb
import id.qrislistener.app.health.HealthChecks
import id.qrislistener.app.work.SendWorker
import id.qrislistener.app.work.WorkScheduler
import org.json.JSONObject
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import java.util.UUID

class QrisListenerService : NotificationListenerService() {

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    private var heartbeatJob: Job? = null
    private var aliveJob: Job? = null

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        val prefs = Prefs(this)
        val pkg = sbn.packageName ?: return
        if (pkg !in MerchantApps.PACKAGES) return
        if (pkg !in prefs.enabledApps) return
        if (pkg !in prefs.configPackages()) return
        scope.launch { process(sbn) }
    }

    private suspend fun process(sbn: StatusBarNotification) {
        val prefs = Prefs(this)
        val notification = sbn.notification ?: return
        val extras = notification.extras
        var title = extras.getCharSequence(Notification.EXTRA_TITLE)?.toString() ?: ""
        var text = extras.getCharSequence(Notification.EXTRA_TEXT)?.toString() ?: ""
        var bigText = extras.getCharSequence(Notification.EXTRA_BIG_TEXT)?.toString() ?: ""
        val subText = extras.getCharSequence(Notification.EXTRA_SUB_TEXT)?.toString() ?: ""
        val lines = extras.getCharSequenceArray(Notification.EXTRA_TEXT_LINES)
            ?.joinToString(" ") { it.toString() } ?: ""

        if (title.isBlank() && text.isBlank() && bigText.isBlank()) {
            val fallback = extractFromRemoteViews(notification)
            if (fallback.isNotBlank()) text = fallback
        }
        if (title.isBlank() && text.isBlank() && bigText.isBlank()) return

        val event = QueuedEvent(
            id = UUID.nameUUIDFromBytes(
                "${sbn.key}|${sbn.postTime}".toByteArray(Charsets.UTF_8)
            ).toString(),
            pkg = sbn.packageName,
            title = truncate(title, 300),
            text = truncate(text, 2000),
            bigText = truncate(bigText, 2000),
            subText = truncate(subText, 2000),
            lines = truncate(lines, 2000),
            groupSummary = (notification.flags and Notification.FLAG_GROUP_SUMMARY) != 0,
            postedAt = sbn.postTime,
            queuedAt = System.currentTimeMillis(),
        )
        QueueDb.get(this).dao().insert(event)
        prefs.lastNotificationAt = sbn.postTime
        // Kirim langsung dari listener: WorkManager bisa ditunda Android sampai lebih dari 1 menit.
        // WorkManager tetap jadi cadangan bila gagal (offline, server mati).
        val sent = runCatching { SendWorker.flushNow(applicationContext) }.getOrDefault(false)
        if (!sent) WorkScheduler.enqueueSend(this)
    }

    private fun extractFromRemoteViews(notification: Notification): String {
        val views: RemoteViews = notification.bigContentView ?: notification.contentView
            ?: return ""
        return runCatching {
            val root = FrameLayout(this)
            val view = views.apply(this, root)
            val texts = LinkedHashSet<String>()
            collectTextViews(view, texts)
            texts.joinToString(" ")
        }.getOrDefault("")
    }

    private fun collectTextViews(view: View, out: MutableSet<String>) {
        if (view is TextView) {
            val t = view.text?.toString()?.trim().orEmpty()
            if (t.isNotEmpty()) out += t
        }
        if (view is ViewGroup) {
            for (i in 0 until view.childCount) collectTextViews(view.getChildAt(i), out)
        }
    }

    private fun truncate(s: String, max: Int): String {
        if (s.length <= max) return s
        var end = max
        if (Character.isHighSurrogate(s[end - 1])) end--
        return s.substring(0, end)
    }

    override fun onListenerConnected() {
        super.onListenerConnected()
        val prefs = Prefs(this)
        prefs.listenerConnected = true
        // Putar ulang notifikasi aktif untuk mengejar yang terlewat (aman:
        // id dedupe deterministik + INSERT OR IGNORE).
        runCatching { activeNotifications?.forEach { onNotificationPosted(it) } }
        // Sering ditolak Android bila tersambung saat aplikasi di latar (setelah update atau
        // restart); keepAlive() dari aplikasi yang terbuka mengulanginya.
        if (prefs.isPaired) tryStartForeground()
        aliveJob?.cancel()
        aliveJob = scope.launch {
            while (true) {
                val p = Prefs(this@QrisListenerService)
                val up = SystemClock.uptimeMillis()
                val el = SystemClock.elapsedRealtime()
                val gap = frozenGapMs(p.aliveTickUptime, p.aliveTickElapsed, up, el)
                if (gap > 0) {
                    p.recordFreeze(System.currentTimeMillis(), gap)
                }
                p.aliveTickUptime = up
                p.aliveTickElapsed = el
                delay(ALIVE_TICK_MS)
            }
        }
        heartbeatJob?.cancel()
        heartbeatJob = scope.launch {
            while (true) {
                delay(Prefs(this@QrisListenerService).heartbeatSeconds() * 1000L)
                sendHeartbeat()
                WorkScheduler.enqueueSend(this@QrisListenerService)
            }
        }
    }

    override fun onListenerDisconnected() {
        Prefs(this).listenerConnected = false
        heartbeatJob?.cancel()
        aliveJob?.cancel()
        // Akses notifikasi dimatikan lalu dinyalakan bukan pembekuan.
        Prefs(this).aliveTickUptime = 0
        runCatching {
            requestRebind(android.content.ComponentName(this, QrisListenerService::class.java))
        }
        super.onListenerDisconnected()
    }

    private suspend fun sendHeartbeat() {
        val prefs = Prefs(this)
        if (!prefs.isPaired) return
        runCatching {
            Discovery.refresh(prefs)
            val payload = JSONObject()
                .put("appVersion", ApiClient.APP_VERSION)
                .put("versionCode", BuildConfig.VERSION_CODE)
                .put("queue", QueueDb.get(this).dao().pendingCount())
                .put("dropped", prefs.dropped)
                .put("lastNotificationAt", prefs.lastNotificationAt)
                .put("listenerConnected", true)
                .put("frozenGapSec", prefs.lastFrozenGapMs / 1000)
                .put("lastFrozenAt", prefs.lastFrozenAt)
            val response = ApiClient(this, prefs).heartbeat(payload)
            prefs.lastHeartbeatAt = System.currentTimeMillis()
            response.optJSONObject("config")?.let { prefs.configJson = it.toString() }
        }
    }

    override fun onDestroy() {
        scope.cancel()
        super.onDestroy()
    }

    private fun startForegroundStatus() {
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(
            NotificationChannel("status", "Status Listener", NotificationManager.IMPORTANCE_LOW)
        )
        val openApp = PendingIntent.getActivity(
            this, 0,
            Intent(this, MainActivity::class.java)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        val notif = NotificationCompat.Builder(this, "status")
            .setSmallIcon(R.drawable.ic_stat_listener)
            .setContentTitle("QRISTrack aktif")
            .setContentText("Memantau notifikasi pembayaran. Ketuk untuk membuka aplikasi.")
            .setContentIntent(openApp)
            .setOngoing(true)
            .build()
        if (Build.VERSION.SDK_INT >= 34) {
            startForeground(1, notif, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
        } else {
            startForeground(1, notif)
        }
    }

    // Gagal memulai foreground tidak melempar ke pemanggil, tetapi dicatat supaya tab Status
    // bisa memperingatkan kasir; listener tidak dijamin tetap hidup tanpanya.
    private fun tryStartForeground() {
        val prefs = Prefs(this)
        runCatching { startForegroundStatus() }
            .onSuccess { prefs.foregroundFailedAt = 0 }
            .onFailure { prefs.foregroundFailedAt = System.currentTimeMillis() }
    }

    // Datang dari keepAlive(); startForegroundService mewajibkan startForeground di sini.
    // Tidak sticky: binding listener oleh sistem sudah menghidupkan ulang service ini.
    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        tryStartForeground()
        return START_NOT_STICKY
    }

    companion object {
        /**
         * Jalankan layanan latar depan dari aplikasi yang sedang terbuka, saat Android
         * mengizinkannya. Tanpa layanan ini proses bisa dibekukan di latar, dan notifikasi
         * pembayaran baru terbaca ketika aplikasi dibuka.
         */
        fun keepAlive(context: Context) {
            val prefs = Prefs(context)
            if (!prefs.isPaired || !HealthChecks.notificationAccessEnabled(context)) return
            runCatching {
                ContextCompat.startForegroundService(
                    context, Intent(context, QrisListenerService::class.java)
                )
            }
                .onSuccess { prefs.foregroundFailedAt = 0 }
                .onFailure { prefs.foregroundFailedAt = System.currentTimeMillis() }
        }
    }
}
