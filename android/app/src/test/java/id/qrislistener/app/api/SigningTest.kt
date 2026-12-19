package id.qrislistener.app.api

import org.junit.Assert.assertEquals
import org.junit.Test

/** Vektor yang sama dengan server Python dan Next.js. */
class SigningTest {
    private val k = "k".repeat(32).toByteArray()

    @Test
    fun vektorAscii() {
        assertEquals(
            "614f86ec3c9d55a3936b8960f39aa874a0926e0f4a983f44a07dcc3d29808235",
            Signing.signature(k, "1766102400", "POST", "/v1/listener/heartbeat", "{\"a\":1}")
        )
    }

    @Test
    fun vektorUtf8() {
        assertEquals(
            "f986c142567f3a16282dbb12b9d10710b6410709832885b943b0da1fb1b7dea5",
            Signing.signature(k, "1766102400", "POST", "/v1/listener/heartbeat", "{\"t\":\"Gorengan Léon\"}")
        )
    }
}
