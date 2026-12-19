package com.easypay.listener

/**
 * Decides whether an incoming SMS looks like a bank credit alert.
 * Only these messages are uploaded; everything else stays on the phone.
 */
object SmsFilter {
    private val credit = Regex("\\b(credited|credit|received|deposited)\\b", RegexOption.IGNORE_CASE)
    private val debit = Regex("\\bdebit(ed)?\\b", RegexOption.IGNORE_CASE)
    private val amount = Regex("(Rs\\.?|INR|\u20b9)\\s*[0-9]", RegexOption.IGNORE_CASE)

    fun looksLikeBankCredit(sender: String?, body: String?): Boolean {
        if (sender.isNullOrBlank() || body.isNullOrBlank()) {
            return false
        }
        // Bank alerts come from alphanumeric sender IDs (VM-HDFCBK); personal numbers are digits.
        if (!sender.any { it.isLetter() }) {
            return false
        }
        if (debit.containsMatchIn(body)) {
            return false
        }
        return credit.containsMatchIn(body) && amount.containsMatchIn(body)
    }
}
