package id.qrislistener.app.work

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.util.Log
import androidx.core.app.NotificationCompat
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import id.qrislistener.app.MainActivity
import id.qrislistener.app.Prefs
import id.qrislistener.app.R
import id.qrislistener.app.api.ApiClient
import id.qrislistener.app.api.ApiException
import id.qrislistener.app.api.Discovery
import id.qrislistener.app.db.QueuedEvent
import id.qrislistener.app.db.QueueDb
import id.qrislistener.app.tts.AngkaKeKata
import id.qrislistener.app.tts.TtsAnnouncer
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext

class SendWorker(context: Context, params: WorkerParameters) :
    CoroutineWorker(context, params) {

    override suspend fun doWork(): Result =
        if (flushNow(applicationContext)) Result.success() else Result.retry()

    companion object {
        private const val TAG = "SendWorker"
        private const val SEVEN_DAYS_MS = 604_800_000L

        // Listener dan WorkManager bisa mengirim bersamaan; kunci agar antrean tidak terkirim dua kali.
        private val flushLock = Mutex()

        /**
         * Kirim seluruh antrean sekarang. true = selesai (termasuk ditolak permanen),
         * false = gagal sementara dan perlu diulang (WorkManager sebagai cadangan).
         */
        suspend fun flushNow(ctx: Context): Boolean = flushLock.withLock {
            withContext(Dispatchers.IO) { flush(ctx.applicationContext) }
        }

        private suspend fun flush(ctx: Context): Boolean {
            val prefs = Prefs(ctx)
            if (!prefs.isPaired) return true
            runCatching { Discovery.refresh(prefs) }
            val dao = QueueDb.get(ctx).dao()
            val cutoff = System.currentTimeMillis() - SEVEN_DAYS_MS
            val pruned = dao.pruneQueue(cutoff)
            if (pruned > 0) prefs.dropped = prefs.dropped + pruned
            dao.pruneSent(cutoff)

            val pending = dao.pending()
            if (pending.isEmpty()) return true
            val api = ApiClient(ctx, prefs)
            return try {
                for (batch in batches(pending)) {
                    sendBatch(ctx, api, dao, prefs, batch)
                }
                true
            } catch (e: ApiException) {
                if (e.code == "device_revoked") {
                    notifyRevoked(ctx)
                    prefs.wipe()
                    true
                } else if (isPermanent(e)) {
                    Log.w(TAG, "server refused batch: ${e.code} ${e.message}")
                    true
                } else {
                    false
                }
            } catch (e: IOException) {
                false
            }
        }

        private suspend fun sendBatch(
            ctx: Context,
            api: ApiClient,
            dao: id.qrislistener.app.db.QueueDao,
            prefs: Prefs,
            batch: List<QueuedEvent>,
        ) {
            val events = JSONArray()
            batch.forEach { events.put(it.toJson()) }
            try {
                val response = api.postEvents(events)
                val results = response.optJSONArray("results") ?: JSONArray()
                val acked = mutableListOf<String>()
                val byId = batch.associateBy { it.id }
                for (i in 0 until results.length()) {
                    val r = results.optJSONObject(i) ?: continue
                    val id = r.optString("id")
                    acked += id
                    handleOutcome(ctx, prefs, byId[id], r.optString("outcome"), r.optLong("amount"))
                }
                if (acked.isNotEmpty()) dao.markSent(acked, System.currentTimeMillis())
            } catch (e: ApiException) {
                if (e.status == 413 && batch.size > 1) {
                    val mid = batch.size / 2
                    sendBatch(ctx, api, dao, prefs, batch.subList(0, mid))
                    sendBatch(ctx, api, dao, prefs, batch.subList(mid, batch.size))
                } else if (isPermanent(e)) {
                    Log.w(TAG, "server refused ${batch.size} events: ${e.code} ${e.message}")
                    dao.markSent(batch.map { it.id }, System.currentTimeMillis())
                } else {
                    throw e
                }
            }
        }

        private fun isPermanent(e: ApiException): Boolean =
            e.status in 400..499 && e.status !in setOf(401, 408, 429)

        private fun handleOutcome(
            ctx: Context, prefs: Prefs, event: QueuedEvent?, outcome: String, amount: Long
        ) {
            val ageMs = if (event != null) System.currentTimeMillis() - event.postedAt else Long.MAX_VALUE
            when (outcome) {
                "paid", "paid_late" -> {
                    if (ageMs < 600_000 && prefs.speakPaid && amount > 0) {
                        TtsAnnouncer.speakPaid(ctx, amount)
                    }
                }
                "unmatched" -> {
                    notifyUnmatched(ctx, amount)
                    if (prefs.speakUnmatched && amount > 0) {
                        TtsAnnouncer.speak(
                            ctx,
                            "Pembayaran ${AngkaKeKata.convert(amount)} rupiah belum cocok"
                        )
                    }
                }
                "invalid" -> Log.w(TAG, "event invalid: ${event?.id}")
            }
        }

        private fun batches(events: List<QueuedEvent>): List<List<QueuedEvent>> {
            val out = mutableListOf<List<QueuedEvent>>()
            var current = mutableListOf<QueuedEvent>()
            var bytes = 0
            for (ev in events) {
                val size = ev.toJson().toString().toByteArray(Charsets.UTF_8).size
                if (current.size >= 50 || (bytes + size > 49_152 && current.isNotEmpty())) {
                    out += current
                    current = mutableListOf()
                    bytes = 0
                }
                current += ev
                bytes += size
            }
            if (current.isNotEmpty()) out += current
            return out
        }

        private fun QueuedEvent.toJson(): JSONObject = JSONObject()
            .put("id", id).put("pkg", pkg).put("title", title).put("text", text)
            .put("bigText", bigText).put("subText", subText).put("lines", lines)
            .put("groupSummary", groupSummary).put("postedAt", postedAt)
            .put("queuedAt", queuedAt)

        private fun notifyUnmatched(ctx: Context, amount: Long) {
            val nm = ctx.getSystemService(NotificationManager::class.java)
            nm.createNotificationChannel(
                NotificationChannel("payments", "Pembayaran", NotificationManager.IMPORTANCE_HIGH)
            )
            val intent = Intent(ctx, MainActivity::class.java)
                .putExtra("checkAmount", amount)
            val pending = PendingIntent.getActivity(
                ctx, 1, intent,
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
            )
            val notif = NotificationCompat.Builder(ctx, "payments")
                .setSmallIcon(R.drawable.ic_stat_listener)
                .setContentTitle("Pembayaran belum cocok")
                .setContentText("Nominal Rp$amount tidak cocok dengan tagihan mana pun. Ketuk untuk cek.")
                .setContentIntent(pending)
                .setAutoCancel(true)
                .build()
            runCatching { nm.notify(2, notif) }
        }

        private fun notifyRevoked(ctx: Context) {
            val nm = ctx.getSystemService(NotificationManager::class.java)
            nm.createNotificationChannel(
                NotificationChannel("alerts", "Peringatan", NotificationManager.IMPORTANCE_HIGH)
            )
            val openApp = PendingIntent.getActivity(
                ctx, 3,
                Intent(ctx, MainActivity::class.java)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP),
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
            )
            val notif = NotificationCompat.Builder(ctx, "alerts")
                .setSmallIcon(R.drawable.ic_stat_listener)
                .setContentTitle("Perangkat dicabut")
                .setContentText("Akses perangkat ini dicabut dari dashboard. Ketuk untuk menghubungkan ulang.")
                .setContentIntent(openApp)
                .setAutoCancel(true)
                .build()
            runCatching { nm.notify(3, notif) }
        }
    }
}
