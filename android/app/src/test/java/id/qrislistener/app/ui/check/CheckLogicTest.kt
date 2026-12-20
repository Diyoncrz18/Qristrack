package id.qrislistener.app.ui.check

import org.junit.Assert.assertEquals
import org.junit.Test

class CheckLogicTest {
    @Test fun groupThousands_cases() {
        assertEquals("", groupThousands("")); assertEquals("0", groupThousands("0"))
        assertEquals("25.000", groupThousands("25000")); assertEquals("1.000.000", groupThousands("1000000"))
    }
    @Test fun offsets_25000() {
        assertEquals(listOf(0, 1, 2, 4, 5, 6), (0..5).map { originalToTransformed(5, it) })
        assertEquals(listOf(0, 1, 2, 2, 3, 4, 5), (0..6).map { transformedToOriginal(5, it) })
    }
    @Test fun checkResult_cases() {
        assertEquals(CheckResult.Found("8f3a2c1d…", "Lunas"), checkResultOf(true, "8f3a2c1d9b7e", "paid"))
        assertEquals(CheckResult.Found(null, null), checkResultOf(true, null, null))
        assertEquals(CheckResult.NotFound, checkResultOf(false, null, null))
    }
}
