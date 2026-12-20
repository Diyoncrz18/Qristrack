package id.qrislistener.app.ui.pairing

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class PairingLogicTest {
    @Test fun blankCode() = assertEquals(PairField.CODE, pairingProblem("", "", false, "https://a.id")?.field)
    @Test fun linkNotRecognized() {
        val p = pairingProblem("qrislistener://x", "qrislistener://x", false, "https://a.id")
        assertEquals(PairField.CODE, p?.field); assertTrue(p!!.message.startsWith("QR tidak dikenali"))
    }
    @Test fun httpRejected() = assertEquals(PairProblem(PairField.SERVER, "Alamat server harus diawali https://"),
        pairingProblem("K7M2Q9XA", "K7M2Q9XA", true, "http://a.id"))
    @Test fun valid() = assertNull(pairingProblem("K7M2Q9XA", "K7M2Q9XA", true, "https://a.id"))
}
