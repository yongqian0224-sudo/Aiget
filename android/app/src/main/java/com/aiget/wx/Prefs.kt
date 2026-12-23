package com.aiget.wx

import android.content.Context
import android.content.SharedPreferences

/** 本地设置：服务器地址、登录 token、各个开关。 */
object Prefs {
    private fun sp(c: Context): SharedPreferences =
        c.applicationContext.getSharedPreferences("cfg", Context.MODE_PRIVATE)

    fun server(c: Context): String = sp(c).getString("server", "") ?: ""
    fun setServer(c: Context, v: String) = sp(c).edit().putString("server", v.trim().trimEnd('/')).apply()

    fun phone(c: Context): String = sp(c).getString("phone", "") ?: ""
    fun setPhone(c: Context, v: String) = sp(c).edit().putString("phone", v.trim()).apply()

    fun token(c: Context): String = sp(c).getString("token", "") ?: ""
    fun setToken(c: Context, v: String) = sp(c).edit().putString("token", v).apply()

    /** 读取微信消息并上报 */
    fun enabled(c: Context): Boolean = sp(c).getBoolean("enabled", true)
    fun setEnabled(c: Context, v: Boolean) = sp(c).edit().putBoolean("enabled", v).apply()

    /** 拿到 AI 回复后自动发出；关掉时只上报、不发送 */
    fun autoReply(c: Context): Boolean = sp(c).getBoolean("autoReply", true)
    fun setAutoReply(c: Context, v: Boolean) = sp(c).edit().putBoolean("autoReply", v).apply()

    /** 群聊消息也让 AI 回复（默认只上报不回复） */
    fun replyGroups(c: Context): Boolean = sp(c).getBoolean("replyGroups", false)
    fun setReplyGroups(c: Context, v: Boolean) = sp(c).edit().putBoolean("replyGroups", v).apply()
}
