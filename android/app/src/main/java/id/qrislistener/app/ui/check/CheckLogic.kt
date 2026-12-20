package id.qrislistener.app.ui.check

import id.qrislistener.app.ui.statusLabel

fun groupThousands(digits: String): String = buildString {
    digits.forEachIndexed { i, c ->
        if (i > 0 && (digits.length - i) % 3 == 0) append('.')
        append(c)
    }
}

// Dots sit before every 3-digit group after the first; an offset exactly on a boundary stays before the dot.
private fun firstGroup(length: Int) = if (length % 3 == 0) 3 else length % 3
private fun dotCount(length: Int) = if (length == 0) 0 else (length - 1) / 3

fun originalToTransformed(length: Int, offset: Int): Int {
    val g = firstGroup(length)
    return offset + (0 until dotCount(length)).count { g + 3 * it < offset }
}

fun transformedToOriginal(length: Int, offset: Int): Int {
    val g = firstGroup(length)
    return offset - (0 until dotCount(length)).count { g + 4 * it < offset }
}

sealed interface CheckResult {
    data class Found(val invoiceShort: String?, val statusLabel: String?) : CheckResult
    data object NotFound : CheckResult
    data class Failed(val message: String) : CheckResult
}

fun checkResultOf(found: Boolean, paymentId: String?, status: String?): CheckResult =
    if (found) CheckResult.Found(paymentId?.take(8)?.plus("…"), status?.let(::statusLabel))
    else CheckResult.NotFound
