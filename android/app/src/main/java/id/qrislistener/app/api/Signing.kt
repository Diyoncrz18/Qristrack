package id.qrislistener.app.api

import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec

/** Penandatangan HMAC-SHA256 murni, dipisah agar bisa dites tanpa Android. */
object Signing {
    /** HMAC-SHA256 hex huruf kecil atas "ts\nmethod\npath\nbody" (UTF-8). */
    fun signature(secret: ByteArray, ts: String, method: String, path: String, body: String): String {
        val mac = Mac.getInstance("HmacSHA256")
        mac.init(SecretKeySpec(secret, "HmacSHA256"))
        return mac.doFinal("$ts\n$method\n$path\n$body".toByteArray(Charsets.UTF_8))
            .joinToString("") { "%02x".format(it) }
    }
}
