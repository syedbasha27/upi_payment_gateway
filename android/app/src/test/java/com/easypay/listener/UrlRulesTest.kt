package com.easypay.listener

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class UrlRulesTest {
    @Test
    fun allowsHttps() {
        assertTrue(UrlRules.isAllowed("https://easypay.onrender.com"))
    }

    @Test
    fun allowsPlainHttpOnlyForLocalHosts() {
        assertTrue(UrlRules.isAllowed("http://10.0.2.2:8000"))
        assertTrue(UrlRules.isAllowed("http://localhost:8000"))
        assertTrue(UrlRules.isAllowed("http://192.168.1.5:8000"))
        assertFalse(UrlRules.isAllowed("http://example.com"))
    }

    @Test
    fun rejectsLookalikeHostsAndEmptyValues() {
        assertFalse(UrlRules.isAllowed("http://localhost.evil.com"))
        assertFalse(UrlRules.isAllowed("http://192.168.1.5.evil.com"))
        assertFalse(UrlRules.isAllowed("https://"))
        assertFalse(UrlRules.isAllowed(""))
    }
}
