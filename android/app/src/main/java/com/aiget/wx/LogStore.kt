package com.aiget.wx

import android.os.Handler
import android.os.Looper
import android.util.Log
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** 最近 200 条运行日志，显示在首页，方便排查。 */
object LogStore {
    private val lines = ArrayDeque<String>()
    private val main = Handler(Looper.getMainLooper())
    private val fmt = SimpleDateFormat("HH:mm:ss", Locale.CHINA)
    var listener: (() -> Unit)? = null

    fun add(msg: String) {
        Log.i("AigetWx", msg)
        synchronized(lines) {
            lines.addFirst("${fmt.format(Date())}  $msg")
            while (lines.size > 200) lines.removeLast()
        }
        main.post { listener?.invoke() }
    }

    fun text(): String = synchronized(lines) { lines.joinToString("\n") }
}
