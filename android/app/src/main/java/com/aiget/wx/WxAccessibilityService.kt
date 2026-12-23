package com.aiget.wx

import android.accessibilityservice.AccessibilityService
import android.app.KeyguardManager
import android.app.PendingIntent
import android.content.Context
import android.graphics.Rect
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.PowerManager
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo

/**
 * 发送回复：点开通知对应的会话 → 核对会话标题 → 填入文字 → 点「发送」→ 回到桌面。
 * 回到桌面是因为微信停在某个会话里时，这个会话的新消息不会弹通知，App 就读不到了。
 */
class WxAccessibilityService : AccessibilityService() {

    private val main = Handler(Looper.getMainLooper())

    override fun onServiceConnected() {
        instance = this
        LogStore.add("无障碍服务已连接")
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {}

    override fun onInterrupt() {}

    override fun onDestroy() {
        if (instance === this) instance = null
        LogStore.add("无障碍服务已断开")
        super.onDestroy()
    }

    fun send(job: Sender.Job, done: (Boolean, String) -> Unit) {
        val power = getSystemService(Context.POWER_SERVICE) as PowerManager
        val keyguard = getSystemService(Context.KEYGUARD_SERVICE) as KeyguardManager
        if (!power.isInteractive) return done(false, "手机屏幕是关的，请设置屏幕常亮")
        if (keyguard.isKeyguardLocked) return done(false, "手机在锁屏状态，请关闭锁屏密码并保持亮屏")
        val pi = job.intent ?: return done(false, "没有会话入口（通知已被清除）")
        try {
            pi.send()
        } catch (e: PendingIntent.CanceledException) {
            return done(false, "会话入口已失效（通知可能已被点开或清除）")
        }
        waitForChat(job, System.currentTimeMillis(), done)
    }

    /** 第一步：等会话页打开，找到输入框并填入文字。 */
    private fun waitForChat(job: Sender.Job, start: Long, done: (Boolean, String) -> Unit) {
        main.postDelayed({
            val root = rootInActiveWindow
            val inChat = root != null && root.packageName == WxNotificationListener.WX_PACKAGE && titleMatches(root, job.chat)
            val edit = if (inChat) findEdit(root!!) else null
            when {
                edit != null -> {
                    val args = Bundle()
                    args.putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, job.text)
                    if (!edit.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args)) {
                        goHome()
                        done(false, "输入框不接受文字")
                    } else {
                        waitForSendButton(System.currentTimeMillis(), done)
                    }
                }
                System.currentTimeMillis() - start > 10_000 -> {
                    goHome()
                    done(false, if (inChat) "没找到输入框（会话可能处于语音输入模式，请切回键盘）" else "没打开「${job.chat}」的会话，或会话标题对不上")
                }
                else -> waitForChat(job, start, done)
            }
        }, 500)
    }

    /** 第二步：填入文字后「发送」按钮才会出现，找到后点击。 */
    private fun waitForSendButton(start: Long, done: (Boolean, String) -> Unit) {
        main.postDelayed({
            val btn = rootInActiveWindow?.let { findSendButton(it) }
            when {
                btn != null -> {
                    btn.performAction(AccessibilityNodeInfo.ACTION_CLICK)
                    main.postDelayed({
                        goHome()
                        done(true, "")
                    }, 800)
                }
                System.currentTimeMillis() - start > 4_000 -> {
                    goHome()
                    done(false, "没找到「发送」按钮")
                }
                else -> waitForSendButton(start, done)
            }
        }, 300)
    }

    private fun goHome() {
        main.postDelayed({ performGlobalAction(GLOBAL_ACTION_HOME) }, 300)
    }

    /** 会话标题在屏幕顶部，用会话名前 8 个字匹配（长名字会被省略号截断）。 */
    private fun titleMatches(root: AccessibilityNodeInfo, chat: String): Boolean {
        val key = chat.take(8)
        val limit = resources.displayMetrics.heightPixels / 4
        val rect = Rect()
        return root.findAccessibilityNodeInfosByText(key).any {
            it.getBoundsInScreen(rect)
            rect.top < limit && it.className?.toString() != "android.widget.EditText"
        }
    }

    private fun findEdit(root: AccessibilityNodeInfo): AccessibilityNodeInfo? =
        bfs(root) { it.className?.toString() == "android.widget.EditText" && it.isVisibleToUser }

    private fun findSendButton(root: AccessibilityNodeInfo): AccessibilityNodeInfo? {
        val node = root.findAccessibilityNodeInfosByText("发送").firstOrNull {
            it.text?.toString()?.trim() == "发送" && it.isVisibleToUser
        } ?: return null
        var n: AccessibilityNodeInfo? = node
        while (n != null && !n.isClickable) n = n.parent
        return n ?: node
    }

    private fun bfs(root: AccessibilityNodeInfo, pred: (AccessibilityNodeInfo) -> Boolean): AccessibilityNodeInfo? {
        val q = ArrayDeque<AccessibilityNodeInfo>()
        q.addLast(root)
        var seen = 0
        while (q.isNotEmpty() && seen < 2000) {
            val n = q.removeFirst()
            seen++
            if (pred(n)) return n
            for (i in 0 until n.childCount) n.getChild(i)?.let { q.addLast(it) }
        }
        return null
    }

    companion object {
        @Volatile
        var instance: WxAccessibilityService? = null
    }
}
