package com.easypay.listener

import android.content.Context
import android.content.SharedPreferences
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

object Config {
    private const val FILE = "easypay_listener"
    private const val KEY_URL = "base_url"
    private const val KEY_DEVICE = "device_key"
    private const val KEY_LOG = "log"
    private const val MAX_LOG_LINES = 20

    private fun prefs(context: Context): SharedPreferences =
        context.applicationContext.getSharedPreferences(FILE, Context.MODE_PRIVATE)

    fun baseUrl(context: Context): String = prefs(context).getString(KEY_URL, "") ?: ""

    fun deviceKey(context: Context): String = prefs(context).getString(KEY_DEVICE, "") ?: ""

    fun save(context: Context, baseUrl: String, deviceKey: String) {
        prefs(context).edit()
            .putString(KEY_URL, baseUrl)
            .putString(KEY_DEVICE, deviceKey)
            .apply()
    }

    fun isConfigured(context: Context): Boolean =
        UrlRules.isAllowed(baseUrl(context)) && deviceKey(context).isNotBlank()

    @Synchronized
    fun appendLog(context: Context, message: String) {
        val stamp = SimpleDateFormat("dd MMM HH:mm:ss", Locale.getDefault()).format(Date())
        val lines = readLog(context).toMutableList()
        lines.add(0, "$stamp  $message")
        prefs(context).edit()
            .putString(KEY_LOG, lines.take(MAX_LOG_LINES).joinToString("\n"))
            .apply()
    }

    fun readLog(context: Context): List<String> =
        (prefs(context).getString(KEY_LOG, "") ?: "").split("\n").filter { it.isNotBlank() }
}
