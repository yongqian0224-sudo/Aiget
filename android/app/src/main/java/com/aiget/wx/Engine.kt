package com.aiget.wx

import android.app.PendingIntent
import android.content.Context
import android.os.Handler
import android.os.Looper
import org.json.JSONObject
import java.util.concurrent.Executors

/**
 * 收到微信消息后的处理流程：
 * 同一会话 6 秒内的连续消息合并成一条 → 上报后端 → 拿到 AI 回复 → 交给无障碍服务发出。
 */
object Engine {
    private const val MERGE_MS = 6_000L

    private class Pending(val isGroup: Boolean) {
        val texts = mutableListOf<String>()
        var sender = ""
        var intent: PendingIntent? = null
        var task: Runnable? = null
    }

    private val main = Handler(Looper.getMainLooper())
    private val io = Executors.newSingleThreadExecutor()
    private val pending = HashMap<String, Pending>()

    fun onIncoming(ctx: Context, chat: String, sender: String, text: String, isGroup: Boolean, intent: PendingIntent?) {
        val app = ctx.applicationContext
        LogStore.add("收到「$chat」${if (isGroup) "($sender)" else ""}：$text")
        main.post {
            val p = pending.getOrPut(chat) { Pending(isGroup) }
            p.texts += text
            p.sender = sender
            if (intent != null) p.intent = intent
            p.task?.let { main.removeCallbacks(it) }
            val r = Runnable { flush(app, chat) }
            p.task = r
            main.postDelayed(r, MERGE_MS)
        }
    }

    private fun flush(ctx: Context, chat: String) {
        val p = pending.remove(chat) ?: return
        val text = p.texts.joinToString("\n")
        val wantReply = Prefs.autoReply(ctx) && (!p.isGroup || Prefs.replyGroups(ctx))
        io.execute {
            try {
                val body = JSONObject()
                    .put("chat", chat)
                    .put("sender", p.sender)
                    .put("text", text)
                    .put("is_group", p.isGroup)
                    .put("want_reply", wantReply)
                val reply = Api.post(ctx, "/api/wx/inbound", body).optString("reply").trim()
                if (!wantReply) {
                    LogStore.add("已上报「$chat」（不自动回复）")
                } else if (reply.isEmpty()) {
                    LogStore.add("AI 判断「$chat」这条不需要回复")
                } else {
                    LogStore.add("AI 回复「$chat」：$reply")
                    Sender.enqueue(ctx, chat, reply, p.intent)
                }
            } catch (e: Exception) {
                LogStore.add("上报失败「$chat」：${e.message}")
            }
        }
    }

    /** 发送结果回传后端（后台线程）。 */
    fun reportSent(ctx: Context, chat: String, text: String, ok: Boolean, error: String = "") {
        io.execute {
            try {
                Api.post(ctx, "/api/wx/sent", JSONObject().put("chat", chat).put("text", text)
                    .put("ok", ok).put("error", error))
            } catch (e: Exception) {
                LogStore.add("回传发送结果失败：${e.message}")
            }
        }
    }
}
