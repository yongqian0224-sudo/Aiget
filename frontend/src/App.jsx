import React, { useEffect, useState } from 'react'
import { api, token } from './api.js'
import Login from './pages/Login.jsx'
import Chat from './pages/Chat.jsx'
import Leads from './pages/Leads.jsx'
import Dashboard from './pages/Dashboard.jsx'
import Settings from './pages/Settings.jsx'

const TABS = [
  ['chat', '对话'],
  ['leads', '线索库'],
  ['dash', '数据看板'],
  ['settings', '设置'],
]

export default function App() {
  const [authed, setAuthed] = useState(!!token.get())
  const [tab, setTab] = useState('chat')
  const [me, setMe] = useState(null)

  useEffect(() => {
    if (!authed) return
    const load = () => api('/auth/me').then(setMe).catch(() => {})
    load()
    const t = setInterval(load, 30000)
    return () => clearInterval(t)
  }, [authed])

  if (!authed) return <Login onDone={() => setAuthed(true)} />

  return (
    <div className="layout">
      <nav className="nav" aria-label="主菜单">
        <div style={{ padding: '0 8px 20px' }}>
          <div style={{ fontWeight: 700, fontSize: 16 }}>获客助手</div>
          <div className="lbl">{me?.phone}</div>
        </div>
        {TABS.map(([id, label]) => (
          <button key={id} className={'nav-btn' + (tab === id ? ' on' : '')} onClick={() => setTab(id)}>
            {label}
          </button>
        ))}
        <div className="card" style={{ marginTop: 'auto', padding: 14 }}>
          <div className="lbl">剩余留资点数</div>
          <div style={{ fontSize: 24, fontWeight: 700 }}>{me?.credits ?? '-'}</div>
          <div className="lbl">每拿到 1 个手机号或微信扣 1 点</div>
        </div>
        <button className="nav-btn" onClick={() => { token.clear(); setAuthed(false) }}>退出登录</button>
      </nav>
      <main className="main">
        {tab === 'chat' && <Chat goLeads={() => setTab('leads')} />}
        {tab === 'leads' && <Leads />}
        {tab === 'dash' && <Dashboard />}
        {tab === 'settings' && <Settings />}
      </main>
    </div>
  )
}
