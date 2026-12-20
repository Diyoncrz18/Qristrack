package id.qrislistener.app.ui.pairing

enum class PairField { SERVER, CODE }

data class PairProblem(val field: PairField, val message: String)

fun pairingProblem(finalCode: String, rawCode: String, parsed: Boolean, finalApi: String): PairProblem? = when {
    finalCode.isBlank() ->
        PairProblem(PairField.CODE, "Isi kode pairing dulu, atau pindai QR dari dashboard.")
    !parsed && rawCode.contains("://") ->
        PairProblem(
            PairField.CODE,
            "QR tidak dikenali sebagai kode pairing. " +
                "Pastikan QR berasal dari menu Perangkat di dashboard server Anda."
        )
    !finalApi.startsWith("https://") ->
        PairProblem(PairField.SERVER, "Alamat server harus diawali https://")
    else -> null
}
