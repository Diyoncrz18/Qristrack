package id.qrislistener.app.listener

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class FreezeDetectorTest {
    @Test fun noBaseline_isNotFrozen() = assertEquals(0L, frozenGapMs(0, 0, 50_000, 50_000))
    @Test fun normalTick_isNotFrozen() = assertEquals(0L, frozenGapMs(10_000, 10_000, 40_000, 40_000))
    @Test fun exactlyThreshold_isNotFrozen() = assertEquals(0L, frozenGapMs(10_000, 10_000, 100_000, 100_000))
    @Test fun awakeGap_isFrozen() = assertEquals(100_000L, frozenGapMs(10_000, 10_000, 110_000, 110_000))
    @Test fun deepSleep_isNotFrozen() = assertEquals(0L, frozenGapMs(10_000, 10_000, 40_000, 610_000))
    @Test fun reboot_isNotFrozen() {
        assertEquals(0L, frozenGapMs(500_000, 500_000, 20_000, 20_000))
        assertEquals(0L, frozenGapMs(500_000, 900_000, 600_000, 30_000))
    }
    @Test fun recent_roundsUp() = assertEquals(2L, recentFrozenMinutes(1_000, 95_000, 2_000, 0))
    @Test fun recent_reportsMinutes() = assertEquals(4L, recentFrozenMinutes(1_000, 240_000, 2_000, 0))
    @Test fun olderThanADay_isCleared() = assertEquals(0L, recentFrozenMinutes(1_000, 245_000, 1_000 + FROZEN_RECENT_MS + 1, 0))
    @Test fun frozenBeforePassedTest_isCleared() = assertEquals(0L, recentFrozenMinutes(1_000, 245_000, 2_000, 1_500))
    @Test fun bgTest_idle() = assertEquals(BgTestResult.Idle, bgTestResult(0, 9_000, 0, 0))
    @Test fun bgTest_running() = assertEquals(BgTestResult.Running(BG_TEST_MS - 60_000), bgTestResult(1_000, 61_000, 0, 0))
    @Test fun bgTest_passed() = assertEquals(BgTestResult.Passed, bgTestResult(1_000, 1_000 + BG_TEST_MS, 500, 120_000))
    @Test fun bgTest_failsEarlyOnFreeze() = assertEquals(BgTestResult.Failed(2), bgTestResult(1_000, 61_000, 50_000, 120_000))
    @Test fun aliveTick_freshWithinThreshold() = assertTrue(aliveTickFresh(10_000, 100_000))
    @Test fun aliveTick_staleAfterThaw() = assertFalse(aliveTickFresh(10_000, 100_001))
    @Test fun aliveTick_noBaseline() = assertFalse(aliveTickFresh(0, 50_000))
    @Test fun aliveTick_reboot() = assertFalse(aliveTickFresh(500_000, 20_000))
    @Test fun awake_enoughAfterTwoMinutes() = assertTrue(awakeEnough(10_000, 130_000))
    @Test fun awake_sleptMostOfTest() = assertFalse(awakeEnough(10_000, 30_000))
    @Test fun awake_noStart() = assertFalse(awakeEnough(0, 500_000))
    @Test fun awake_reboot() = assertFalse(awakeEnough(500_000, 20_000))
    @Test fun futureFreeze_isNotRecent() = assertEquals(0L, recentFrozenMinutes(5_000, 240_000, 2_000, 0))
}
