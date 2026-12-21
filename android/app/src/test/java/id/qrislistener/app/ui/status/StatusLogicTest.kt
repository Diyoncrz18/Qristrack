package id.qrislistener.app.ui.status

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

private const val NOW = 1_800_000_000_000L

class StatusLogicTest {
    @Test fun accessOff_winsOverEverything() {
        val h = heroFor(false, false, 0, true, 0L, NOW, "")
        assertEquals("Perlu tindakan", h.title); assertEquals(Tone.BAD, h.tone)
        assertTrue(h.body.startsWith("Akses notifikasi belum aktif"))
    }
    @Test fun keepAliveFailed_isBad_afterAccess() {
        val h = heroFor(true, true, 0, true, NOW, NOW, "")
        assertEquals("Perlu tindakan", h.title); assertEquals(Tone.BAD, h.tone)
        assertTrue(h.body.startsWith("Android tidak mengizinkan QRISTrack tetap berjalan"))
        assertTrue(heroFor(false, true, 0, false, NOW, NOW, "").body.startsWith("Akses notifikasi belum aktif"))
    }
    @Test fun frozen_isBad_withMinutes() {
        val h = heroFor(true, false, 4, false, NOW, NOW, "")
        assertEquals("Perlu tindakan", h.title); assertEquals(Tone.BAD, h.tone)
        assertTrue(h.body.startsWith("HP sempat membekukan QRISTrack selama 4 menit"))
    }
    @Test fun keepAliveFailed_winsOverFrozen() =
        assertTrue(heroFor(true, true, 4, false, NOW, NOW, "").body.startsWith("Android tidak mengizinkan"))
    @Test fun clockWrong_winsOverFrozen() =
        assertTrue(heroFor(true, false, 4, true, NOW, NOW, "").body.startsWith("Jam HP tidak sinkron"))
    @Test fun stale_winsOverFrozen() =
        assertEquals("Koneksi bermasalah", heroFor(true, false, 4, false, NOW - STALE_MS - 1, NOW, "8 menit lalu").title)
    @Test fun clockWrong_isWarn() {
        val h = heroFor(true, false, 0, true, NOW - 1_000, NOW, "")
        assertEquals("Perlu tindakan", h.title); assertEquals(Tone.WARN, h.tone)
        assertTrue(h.body.startsWith("Jam HP tidak sinkron"))
    }
    @Test fun neverContacted_isUnproven() =
        assertEquals("Belum terbukti terhubung", heroFor(true, false, 0, false, 0L, NOW, "").title)
    @Test fun staleBeyondSevenMinutes_isConnectionProblem() {
        val h = heroFor(true, false, 0, false, NOW - STALE_MS - 1, NOW, "8 menit lalu")
        assertEquals("Koneksi bermasalah", h.title); assertTrue("8 menit lalu" in h.body)
    }
    @Test fun exactlySevenMinutes_isStillListening() =
        assertEquals("Mendengarkan", heroFor(true, false, 0, false, NOW - STALE_MS, NOW, "").title)
    @Test fun fresh_isListening() = assertEquals(Tone.OK, heroFor(true, false, 0, false, NOW, NOW, "").tone)
    @Test fun setupProgress_counts() {
        assertEquals(SetupProgress(3, 3), setupProgress(true, true, true)); assertTrue(setupProgress(true, true, true).complete)
        assertEquals(SetupProgress(1, 3), setupProgress(false, true, false)); assertFalse(setupProgress(false, true, false).complete)
    }
    @Test fun serverHost_stripsSchemeAndPath() {
        assertEquals("qris.tokoanda.id", serverHost("https://qris.tokoanda.id"))
        assertEquals("abc.ngrok-free.app", serverHost("https://abc.ngrok-free.app/"))
        assertEquals("x.test:8443", serverHost("https://x.test:8443/api"))
    }
    @Test fun serverHost_fallsBack() { assertEquals("-", serverHost(null)); assertEquals("bukan url", serverHost("bukan url")) }
}
