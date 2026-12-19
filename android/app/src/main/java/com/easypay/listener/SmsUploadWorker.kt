package com.easypay.listener

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.Data
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequest
import androidx.work.WorkManager
import androidx.work.Worker
import androidx.work.WorkerParameters
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.TimeUnit

/** Uploads one bank credit SMS to EasyPay. WorkManager retries it when offline or on server errors. */
class SmsUploadWorker(context: Context, params: WorkerParameters) : Worker(context, params) {

    override fun doWork(): Result {
        val sender = inputData.getString(KEY_SENDER) ?: return Result.failure()
        val body = inputData.getString(KEY_BODY) ?: return Result.failure()
        val baseUrl = Config.baseUrl(applicationContext).trimEnd('/')
        val deviceKey = Config.deviceKey(applicationContext)
        if (!UrlRules.isAllowed(baseUrl) || deviceKey.isBlank()) {
            Config.appendLog(applicationContext, "Skipped: server address or device key not set")
            return Result.failure()
        }

        var connection: HttpURLConnection? = null
        return try {
            val conn = URL("$baseUrl/v1/ingest/sms").openConnection() as HttpURLConnection
            connection = conn
            conn.requestMethod = "POST"
            conn.connectTimeout = 10_000
            conn.readTimeout = 15_000
            conn.doOutput = true
            conn.setRequestProperty("Content-Type", "application/json")
            conn.setRequestProperty("X-Device-Key", deviceKey)

            val payload = JSONObject()
                .put("sender", sender.take(40))
                .put("body", body.take(1000))
                .toString()
                .toByteArray(Charsets.UTF_8)
            conn.outputStream.use { it.write(payload) }

            val code = conn.responseCode
            val stream = if (code in 200..299) conn.inputStream else conn.errorStream
            val text = stream?.bufferedReader()?.use { it.readText() } ?: ""

            when {
                code in 200..299 -> {
                    Config.appendLog(applicationContext, "Sent: ${summarize(text)}")
                    Result.success()
                }
                code == 429 || code in 500..599 -> retryOrGiveUp("Server busy ($code)")
                else -> {
                    Config.appendLog(applicationContext, "Rejected by server ($code). Check the device key.")
                    Result.failure()
                }
            }
        } catch (e: IOException) {
            retryOrGiveUp("Network problem")
        } finally {
            connection?.disconnect()
        }
    }

    private fun retryOrGiveUp(reason: String): Result {
        return if (runAttemptCount >= MAX_ATTEMPTS) {
            Config.appendLog(applicationContext, "Gave up after $MAX_ATTEMPTS tries: $reason")
            Result.failure()
        } else {
            Result.retry()
        }
    }

    private fun summarize(responseText: String): String {
        return try {
            JSONObject(responseText).optString("result", "ok")
        } catch (e: Exception) {
            "ok"
        }
    }

    companion object {
        private const val KEY_SENDER = "sender"
        private const val KEY_BODY = "body"
        private const val MAX_ATTEMPTS = 8

        fun enqueue(context: Context, sender: String, body: String) {
            val data = Data.Builder()
                .putString(KEY_SENDER, sender)
                .putString(KEY_BODY, body)
                .build()
            val constraints = Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
            val request = OneTimeWorkRequest.Builder(SmsUploadWorker::class.java)
                .setInputData(data)
                .setConstraints(constraints)
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 15, TimeUnit.SECONDS)
                .build()
            WorkManager.getInstance(context.applicationContext).enqueue(request)
        }
    }
}
