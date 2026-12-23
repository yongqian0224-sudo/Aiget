package com.aiget.wx

import android.content.Context
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

/** 调 Aiget 后端。所有方法都是阻塞的，只能在后台线程调用。 */
object Api {

    fun post(c: Context, path: String, body: JSONObject, auth: Boolean = true): JSONObject =
        request(c, "POST", path, body, auth)

    fun get(c: Context, path: String, auth: Boolean = true): JSONObject =
        request(c, "GET", path, null, auth)

    private fun request(c: Context, method: String, path: String, body: JSONObject?, auth: Boolean): JSONObject {
        val base = Prefs.server(c)
        if (base.isBlank()) throw IOException("还没填写服务器地址")
        val conn = URL(base + path).openConnection() as HttpURLConnection
        try {
            conn.requestMethod = method
            conn.connectTimeout = 15_000
            conn.readTimeout = 90_000 // AI 生成回复可能要十几秒
            conn.setRequestProperty("Accept", "application/json")
            if (auth) conn.setRequestProperty("Authorization", "Bearer " + Prefs.token(c))
            if (body != null) {
                conn.doOutput = true
                conn.setRequestProperty("Content-Type", "application/json; charset=utf-8")
                conn.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
            }
            val code = conn.responseCode
            val stream = if (code in 200..299) conn.inputStream else conn.errorStream
            val text = stream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() } ?: ""
            if (code !in 200..299) {
                val detail = runCatching { JSONObject(text).optString("detail") }.getOrNull()
                throw IOException("HTTP $code ${if (detail.isNullOrBlank()) text.take(200) else detail}")
            }
            return if (text.trimStart().startsWith("{")) JSONObject(text) else JSONObject()
        } finally {
            conn.disconnect()
        }
    }
}
