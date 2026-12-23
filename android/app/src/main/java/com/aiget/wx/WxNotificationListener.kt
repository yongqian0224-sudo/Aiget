package com.aiget.wx

import android.app.Notification
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification

/**
 * 从微信的系统通知里读新消息。
 * 前提：微信「设置 → 消息通知」里打开「通知显示消息详情」，否则通知里只有"你收到了一条消息"。
 */
class WxNotificationListener : NotificationListenerService() {

    private val recent = LinkedHashMap<String, Long>()

    override fun onListenerConnected() {
        LogStore.add("通知读取服务已连接")
    }

    override fun onListenerDisconnected() {
        LogStore.add("通知读取服务已断开，请到首页重新打开权限")
    }

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        if (sbn.packageName != WX_PACKAGE) return
        if (!Prefs.enabled(this) || Prefs.token(this).isBlank()) return
        val n = sbn.notification ?: return
        if (n.flags and Notification.FLAG_GROUP_SUMMARY != 0) return

        val ex = n.extras
        val title = ex.getCharSequence(Notification.EXTRA_TITLE)?.toString()?.trim().orEmpty()
        var text = ex.getCharSequence(Notification.EXTRA_TEXT)?.toString()?.trim().orEmpty()
        if (title.isEmpty() || text.isEmpty()) return

        // 隐藏了消息详情的通知读不到内容
        if (title == "微信" || HIDDEN.containsMatchIn(text)) {
            LogStore.add("读不到消息内容：请在微信「设置→消息通知」打开「通知显示消息详情」")
            return
        }
        if (title in SKIP_CHATS) return

        // 多条未读时前面有 "[3条]"
        text = COUNT_PREFIX.replace(text, "")
        // 旧版私聊格式 "名字: 内容"
        if (text.startsWith("$title: ") || text.startsWith("$title：")) {
            text = text.substring(title.length + 2)
        }

        // 群聊格式 "发言人: 内容"
        var sender = title
        var isGroup = false
        GROUP_LINE.matchEntire(text)?.let {
            sender = it.groupValues[1]
            text = it.groupValues[2]
            isGroup = true
        }
        if (text.isBlank()) return

        // 微信更新通知时会重复推送同一条，60 秒内去重
        val now = System.currentTimeMillis()
        val key = "$title|$sender|$text"
        synchronized(recent) {
            recent.entries.removeAll { now - it.value > 60_000 }
            if (recent.containsKey(key)) return
            recent[key] = now
        }

        Engine.onIncoming(this, title, sender, text, isGroup, n.contentIntent)
    }

    companion object {
        const val WX_PACKAGE = "com.tencent.mm"
        private val COUNT_PREFIX = Regex("^\\[\\d+条]\\s*")
        private val HIDDEN = Regex("^你收到了\\d*条")
        private val GROUP_LINE = Regex("^([^:：\\n]{1,32})[:：] (.+)$", RegexOption.DOT_MATCHES_ALL)
        private val SKIP_CHATS = setOf(
            "微信团队", "文件传输助手", "微信支付", "服务通知", "订阅号消息", "腾讯新闻", "微信运动", "公众号",
        )
    }
}
