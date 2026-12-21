package id.qrislistener.app.listener

const val ALIVE_TICK_MS = 30_000L
const val FROZEN_GAP_MS = 90_000L
const val FROZEN_RECENT_MS = 24 * 60 * 60_000L
const val BG_TEST_MS = 5 * 60_000L
const val BG_TEST_MIN_AWAKE_MS = FROZEN_GAP_MS + ALIVE_TICK_MS

/** Lama proses tidak berjalan padahal CPU menyala (uptime maju, bukan tidur dalam). 0 bila wajar atau restart. */
fun frozenGapMs(prevUptime: Long, prevElapsed: Long, nowUptime: Long, nowElapsed: Long): Long {
    if (prevUptime <= 0 || nowUptime < prevUptime || nowElapsed < prevElapsed) return 0
    val gap = nowUptime - prevUptime
    return if (gap > FROZEN_GAP_MS) gap else 0
}

/** Detak hidup listener masih baru menurut uptime; bila lebih lama dari FROZEN_GAP_MS, pembekuan mungkin baru akan dicatat. */
fun aliveTickFresh(aliveTickUptime: Long, nowUptime: Long): Boolean =
    aliveTickUptime > 0 && nowUptime - aliveTickUptime in 0..FROZEN_GAP_MS

/** CPU menyala cukup lama selama tes; uptime berhenti saat tidur dalam, jadi tes yang tertidur tidak membuktikan apa pun. */
fun awakeEnough(startUptime: Long, nowUptime: Long): Boolean =
    startUptime > 0 && nowUptime - startUptime >= BG_TEST_MIN_AWAKE_MS

private fun minutesUp(ms: Long) = (ms + 59_999) / 60_000

fun recentFrozenMinutes(lastFrozenAt: Long, lastFrozenGapMs: Long, now: Long, clearedAt: Long): Long =
    if (lastFrozenAt > clearedAt && now - lastFrozenAt in 0..FROZEN_RECENT_MS) minutesUp(lastFrozenGapMs) else 0

sealed interface BgTestResult {
    data object Idle : BgTestResult
    data class Running(val remainingMs: Long) : BgTestResult
    data object Passed : BgTestResult
    data class Failed(val gapMin: Long) : BgTestResult
}

fun bgTestResult(startedAt: Long, now: Long, lastFrozenAt: Long, lastFrozenGapMs: Long): BgTestResult = when {
    startedAt <= 0 -> BgTestResult.Idle
    lastFrozenAt >= startedAt -> BgTestResult.Failed(minutesUp(lastFrozenGapMs))
    now - startedAt < BG_TEST_MS -> BgTestResult.Running(BG_TEST_MS - (now - startedAt))
    else -> BgTestResult.Passed
}
