package com.easypay.listener

/**
 * The device key is a secret, so it is only ever sent over https.
 * Plain http is allowed only for local development servers.
 */
object UrlRules {
    private val localHosts = listOf("10.0.2.2", "localhost", "127.0.0.1")
    private val privateLan = Regex("^192\\.168\\.\\d{1,3}\\.\\d{1,3}$")

    fun isAllowed(url: String): Boolean {
        val value = url.trim().lowercase()
        if (value.startsWith("https://")) {
            return value.length > "https://".length
        }
        if (!value.startsWith("http://")) {
            return false
        }
        val host = value.removePrefix("http://").substringBefore('/').substringBefore(':')
        return host in localHosts || privateLan.matches(host)
    }
}
