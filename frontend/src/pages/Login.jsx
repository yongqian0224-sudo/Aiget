import React, { useState } from 'react'
import { api, token } from '../api.js'

export default function Login({ onDone }) {
  const [phone, setPhone] = useState('')
  const [code, setCode] = useState('')
  const [wait, setWait] = useState(0)
  const [err, setErr] = useState('')

  const send = async () => {
    setErr('')
    try {
      await api('/auth/send_code', { method: 'POST', body: { phone } })
      setWait(60)
      const t = setInterval(() => setWait((w) => { if (w <= 1) clearInterval(t); return w - 1 }), 1000)
    } catch (e) { setErr(e.message) }
  }
  const login = async () => {
    setErr('')
    try {
      const { token: t } = await api('/auth/login', { method: 'POST', body: { phone, code } })
      token.set(t)
      onDone()
    } catch (e) { setErr(e.message) }
  }

  return (
    <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 16 }}>
      <div className="card" style={{ width: 400, maxWidth: '100%', display: 'flex', flexDirection: 'column', gap: 14, padding: 28 }}>
        <h1>说说你的生意，我帮你找客户</h1>
        <p className="muted" style={{ margin: 0 }}>手机号登录，首次登录自动注册</p>
        <label className="field">手机号
          <input className="input" type="tel" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="请输入手机号" />
        </label>
        <label className="field">验证码
          <div className="row" style={{ flexWrap: 'nowrap' }}>
            <input className="input" value={code} onChange={(e) => setCode(e.target.value)} placeholder="6 位验证码" />
            <button className="btn2" style={{ whiteSpace: 'nowrap' }} disabled={wait > 0} onClick={send}>
              {wait > 0 ? `${wait}s 后重发` : '获取验证码'}
            </button>
          </div>
        </label>
        {err && <div className="err">{err}</div>}
        <button className="btn" onClick={login}>登录</button>
      </div>
    </div>
  )
}
