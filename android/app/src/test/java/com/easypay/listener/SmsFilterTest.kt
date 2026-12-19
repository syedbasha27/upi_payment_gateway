package com.easypay.listener

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SmsFilterTest {
    @Test
    fun acceptsBankCreditFromAlphanumericSender() {
        assertTrue(
            SmsFilter.looksLikeBankCredit(
                "VM-HDFCBK",
                "Rs 499.37 credited to a/c XX1234 by UPI Ref No 412345678901",
            ),
        )
    }

    @Test
    fun rejectsPersonalNumbers() {
        assertFalse(SmsFilter.looksLikeBankCredit("+919876543210", "Rs 499.37 credited to your account"))
    }

    @Test
    fun rejectsDebitMessages() {
        assertFalse(SmsFilter.looksLikeBankCredit("VM-HDFCBK", "Rs 499.37 debited from a/c XX1234"))
    }

    @Test
    fun rejectsOtpAndEmptyMessages() {
        assertFalse(SmsFilter.looksLikeBankCredit("VM-HDFCBK", "Your OTP is 123456"))
        assertFalse(SmsFilter.looksLikeBankCredit("VM-HDFCBK", ""))
        assertFalse(SmsFilter.looksLikeBankCredit(null, "Rs 10 credited"))
    }
}
