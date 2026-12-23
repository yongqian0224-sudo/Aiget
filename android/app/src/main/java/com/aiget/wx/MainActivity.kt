package com.aiget.wx

import android.app.Activity
import android.content.ComponentName
import android.content.Intent
import android.graphics.Typeface
import android.os.Bundle
import android.provider.Settings
import android.service.notification.NotificationListenerService
import android.text.InputType
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Switch
import android.widget.TextView
import android.widget.Toast
import org.json.JSONObject
import kotlin.concurrent.thread

class MainActivity : Activity() {

    private lateinit var server: EditText
    private lateinit var phone: EditText
    private lateinit var code: EditText
    private lateinit var status: TextView
    private lateinit var log: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        title = getString(R.string.app_name)

        val pad = dp(16)
        val col = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad, pad, pad)
        }

        col.addView(label("1. 服务器与登录"))
        server = input("服务器地址，例如 http://1.2.3.4:8080", Prefs.server(this), InputType.TYPE_TEXT_VARIATION_URI)
        phone = input("手机号（和网页后台同一个）", Prefs.phone(this), InputType.TYPE_CLASS_PHONE)
        code = input("短信验证码", "", InputType.TYPE_CLASS_NUMBER)
        col.addView(server)
        col.addView(phone)
        col.addView(row(button("获取验证码") { sendCode() }, button("登录") { login() }))
        col.addView(code)
        col.addView(button("测试连接") { testServer() })

        col.addView(label("2. 授权（两项都要开）"))
        col.addView(button("打开「通知使用权」→ 允许 AI微信助手") {
            startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS))
        })
        col.addView(button("打开「无障碍」→ 已安装的服务 → AI微信助手") {
            startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        })

        col.addView(label("3. 开关"))
        col.addView(switch("读取微信消息", Prefs.enabled(this)) { Prefs.setEnabled(this, it) })
        col.addView(switch("AI 自动回复", Prefs.autoReply(this)) { Prefs.setAutoReply(this, it) })
        col.addView(switch("群聊也自动回复", Prefs.replyGroups(this)) { Prefs.setReplyGroups(this, it) })

        status = TextView(this).apply { setPadding(0, dp(12), 0, dp(4)) }
        col.addView(status)

        col.addView(TextView(this).apply {
            text = "使用前请确认：\n" +
                "· 微信「我→设置→消息通知」：打开新消息通知和「通知显示消息详情」\n" +
                "· 手机关闭锁屏密码、屏幕常亮、插着电，平时停在桌面\n" +
                "· 本 App 在电池设置里设为「不限制」，并在最近任务里锁定"
            textSize = 13f
            setPadding(0, dp(8), 0, dp(8))
        })

        col.addView(label("运行日志"))
        log = TextView(this).apply {
            typeface = Typeface.MONOSPACE
            textSize = 12f
            setTextIsSelectable(true)
        }
        col.addView(log)

        setContentView(ScrollView(this).apply { addView(col) })
    }

    override fun onResume() {
        super.onResume()
        LogStore.listener = { log.text = LogStore.text() }
        log.text = LogStore.text()
        if (notificationGranted()) {
            // 有些手机被杀后台后通知服务不会自动重连，打开 App 时请求重新绑定
            NotificationListenerService.requestRebind(ComponentName(this, WxNotificationListener::class.java))
        }
        refreshStatus()
    }

    override fun onPause() {
        super.onPause()
        LogStore.listener = null
    }

    private fun refreshStatus() {
        val logged = Prefs.token(this).isNotBlank()
        status.text = "登录：${if (logged) "✅ 已登录 ${Prefs.phone(this)}" else "❌ 未登录"}\n" +
            "通知使用权：${if (notificationGranted()) "✅ 已开启" else "❌ 未开启"}\n" +
            "无障碍：${if (WxAccessibilityService.instance != null) "✅ 已开启" else "❌ 未开启"}"
    }

    private fun notificationGranted(): Boolean {
        val flat = Settings.Secure.getString(contentResolver, "enabled_notification_listeners") ?: return false
        return flat.contains(packageName)
    }

    private fun saveServer() {
        Prefs.setServer(this, server.text.toString())
        Prefs.setPhone(this, phone.text.toString())
    }

    private fun sendCode() {
        saveServer()
        background("验证码已发送") {
            Api.post(this, "/api/auth/send_code", JSONObject().put("phone", Prefs.phone(this)), auth = false)
        }
    }

    private fun login() {
        saveServer()
        val c = code.text.toString().trim()
        background("登录成功") {
            val r = Api.post(this, "/api/auth/login", JSONObject().put("phone", Prefs.phone(this)).put("code", c), auth = false)
            Prefs.setToken(this, r.getString("token"))
            LogStore.add("登录成功")
        }
    }

    private fun testServer() {
        saveServer()
        background("服务器连接正常") {
            Api.get(this, "/api/health", auth = false)
            if (Prefs.token(this).isNotBlank()) Api.get(this, "/api/auth/me")
        }
    }

    private fun background(okMsg: String, block: () -> Unit) {
        thread {
            val err = try {
                block(); null
            } catch (e: Exception) {
                e.message ?: e.toString()
            }
            runOnUiThread {
                Toast.makeText(this, err ?: okMsg, Toast.LENGTH_LONG).show()
                if (err != null) LogStore.add("出错：$err")
                refreshStatus()
            }
        }
    }

    // ---- 简单的界面小工具 ----
    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()

    private fun label(t: String) = TextView(this).apply {
        text = t
        textSize = 16f
        setTypeface(typeface, Typeface.BOLD)
        setPadding(0, dp(16), 0, dp(4))
    }

    private fun input(hint: String, value: String, type: Int) = EditText(this).apply {
        this.hint = hint
        setText(value)
        inputType = if (type == InputType.TYPE_TEXT_VARIATION_URI) InputType.TYPE_CLASS_TEXT or type else type
        isSingleLine = true
    }

    private fun button(t: String, onClick: () -> Unit) = Button(this).apply {
        text = t
        isAllCaps = false
        setOnClickListener { onClick() }
    }

    private fun row(vararg views: View) = LinearLayout(this).apply {
        orientation = LinearLayout.HORIZONTAL
        views.forEach { addView(it, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f)) }
    }

    private fun switch(t: String, checked: Boolean, onChange: (Boolean) -> Unit) = Switch(this).apply {
        text = t
        isChecked = checked
        setPadding(0, dp(8), 0, dp(8))
        setOnCheckedChangeListener { _, v -> onChange(v) }
    }
}
