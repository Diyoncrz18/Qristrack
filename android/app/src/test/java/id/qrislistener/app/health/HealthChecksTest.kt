package id.qrislistener.app.health

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class HealthChecksTest {
    @Test fun transsionBrands() {
        assertTrue(isTranssionBrand("INFINIX MOBILITY LIMITED", "Infinix"))
        assertTrue(isTranssionBrand("TECNO", "TECNO")); assertTrue(isTranssionBrand("itel", "itel"))
        assertFalse(isTranssionBrand("Xiaomi", "Redmi"))
    }
}
