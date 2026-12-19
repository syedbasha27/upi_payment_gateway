package com.easypay.listener

import android.Manifest
import android.app.Activity
import android.content.pm.PackageManager
import android.os.Bundle
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import android.widget.Toast
import java.net.HttpURLConnection
import java.net.URL

class MainActivity : Activity() {
    private lateinit var urlInput: EditText
    private lateinit var keyInput: EditText
    private lateinit var statusView: TextView
    private lateinit var logView: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        urlInput = findViewById(R.id.etUrl)
        keyInput = findViewById(R.id.etKey)
        statusView = findViewById(R.id.tvStatus)
        logView = findViewById(R.id.tvLog)

        urlInput.setText(Config.baseUrl(this))
        keyInput.setText(Config.deviceKey(this))

        findViewById<Button>(R.id.btnSave).setOnClickListener { save() }
        findViewById<Button>(R.id.btnPermission).setOnClickListener { requestSmsAccess() }
        findViewById<Button>(R.id.btnTest).setOnClickListener { testConnection() }

        refresh()
    }

    override fun onResume() {
        super.onResume()
        refresh()
    }

    override fun onRequestPermissionsResult(
        requestCode: Int,
        permissions: Array<out String>,
        grantResults: IntArray,
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        refresh()
    }

    private fun hasSmsPermission(): Boolean =
        checkSelfPermission(Manifest.permission.RECEIVE_SMS) == PackageManager.PERMISSION_GRANTED

    private fun requestSmsAccess() {
        if (hasSmsPermission()) {
            toast("SMS access is already allowed")
        } else {
            requestPermissions(arrayOf(Manifest.permission.RECEIVE_SMS), REQUEST_SMS)
        }
    }

    private fun save() {
        val url = urlInput.text.toString().trim().trimEnd('/')
        val key = keyInput.text.toString().trim()
        when {
            !UrlRules.isAllowed(url) -> toast("Use an https:// address (http works only for local testing)")
            key.isEmpty() -> toast("Enter the device key from the dashboard")
            else -> {
                Config.save(this, url, key)
                toast("Saved")
                refresh()
            }
        }
    }

    private fun testConnection() {
        val base = Config.baseUrl(this)
        if (!UrlRules.isAllowed(base)) {
            toast("Save a valid server address first")
            return
        }
        statusView.text = "Testing connection..."
        Thread {
            val message = try {
                val connection = URL("$base/health").openConnection() as HttpURLConnection
                connection.connectTimeout = 8_000
                connection.readTimeout = 8_000
                val code = connection.responseCode
                connection.disconnect()
                if (code == 200) "Server reachable" else "Server answered HTTP $code"
            } catch (e: Exception) {
                "Cannot reach server: ${e.message ?: e.javaClass.simpleName}"
            }
            runOnUiThread {
                Config.appendLog(this@MainActivity, message)
                refresh()
            }
        }.start()
    }

    private fun refresh() {
        val server = if (Config.isConfigured(this)) "Server saved" else "Server not set"
        val permission = if (hasSmsPermission()) "SMS access allowed" else "SMS access needed"
        statusView.text = "$server  \u2022  $permission"
        val lines = Config.readLog(this)
        logView.text = if (lines.isEmpty()) "No activity yet." else lines.joinToString("\n")
    }

    private fun toast(message: String) {
        Toast.makeText(this, message, Toast.LENGTH_SHORT).show()
    }

    companion object {
        private const val REQUEST_SMS = 1001
    }
}
