package com.aiget.wx

import android.app.PendingIntent
import android.content.Context
import android.os.Handler
import android.os.Looper

/** 待发送的回复排队，一条发完再发下一条。 */
object Sender {
    class Job(val chat: String, val text: String, val intent: PendingIntent?)

    private val main = Handler(Looper.getMainLooper())
    private val queue = ArrayDeque<Job>()
    private var busy = false
    private var appCtx: Context? = null

    fun enqueue(ctx: Context, chat: String, text: String, intent: PendingIntent?) {
        appCtx = ctx.applicationContext
        main.post {
            queue.addLast(Job(chat, text, intent))
            next()
        }
    }

    private fun next() {
        if (busy) return
        val job = queue.removeFirstOrNull() ?: return
        val ctx = appCtx ?: return
        val svc = WxAccessibilityService.instance
        if (svc == null) {
            finish(ctx, job, false, "无障碍服务没开启")
            main.post { next() }
            return
        }
        busy = true
        svc.send(job) { ok, err ->
            finish(ctx, job, ok, err)
            busy = false
            main.postDelayed({ next() }, 1_500)
        }
    }

    private fun finish(ctx: Context, job: Job, ok: Boolean, err: String) {
        LogStore.add(if (ok) "已发送给「${job.chat}」" else "发送失败「${job.chat}」：$err")
        Engine.reportSent(ctx, job.chat, job.text, ok, err)
    }
}
