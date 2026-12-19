import React, { useEffect, useState } from 'react'
import { api } from '../api.js'

export default function Settings() {
  const [s, setS] = useState(null)
  const [dy, setDy] = useState(null)
  const [prices, setPrices] = useState([])
  const [q, setQ] = useState('')
  const [a, setA] = useState('')

  const load = () => {
    api('/settings').then(setS).catch(() => {})
    api('/douyin/status').then(setDy).catch(() => {})
    api('/prices').then(setPrices).catch(() => {})
  }
  useEffect(load, [])

  const update = async (patch) => setS(await api('/settings', { method: 'PUT', body: patch }))
  const addPrice = async () => {
    if (!q.trim() || !a.trim()) return
    await api('/prices', { method: 'POST', body: { question: q, answer: a } })
    setQ(''); setA(''); load()
  }
  const delPrice = async (id) => { await api('/prices/' + id, { method: 'DELETE' }); load() }

  if (!s) return <h1>设置</h1>
  return (
    <>
      <h1>设置</h1>
      <div className="row" style={{ alignItems: 'flex-start', gap: 16 }}>
        <div className="card" style={{ flex: '1 1 320px', display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div style={{ fontWeight: 600 }}>账号授权</div>
          <div className="kv"><span>抖音 {dy?.nickname && '· ' + dy.nickname}</span><strong>{dy?.status === 'active' ? '已授权' : '未授权（在对话页授权）'}</strong></div>
          <div className="kv lbl"><span>快手</span><span>第二阶段上线</span></div>
          <div className="kv lbl"><span>小红书</span><span>第二阶段上线</span></div>
        </div>
        <div className="card" style={{ flex: '1 1 320px', display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div style={{ fontWeight: 600 }}>自动触达</div>
          <div className="kv" style={{ alignItems: 'center' }}>
            <span>潜客推送 {s.reach_delay_min} 分钟后自动私信</span>
            <button aria-pressed={s.auto_reach} className={s.auto_reach ? 'btn' : 'btn2'} style={{ borderRadius: 999, minWidth: 88 }}
              onClick={() => update({ auto_reach: !s.auto_reach })}>{s.auto_reach ? '已开启' : '已关闭'}</button>
          </div>
          <label className="field">单号每日私信上限（条）
            <input className="input" type="number" min={1} max={100} value={s.daily_dm_limit}
              onChange={(e) => update({ daily_dm_limit: Number(e.target.value) })} />
          </label>
          <div className="kv"><span>发送间隔</span><strong>随机 {Math.round(s.min_interval_s / 60)}–{Math.round(s.max_interval_s / 60)} 分钟</strong></div>
          {s.paused_reason && <div className="card ask" style={{ padding: 12, fontSize: 13 }}>已暂停：{s.paused_reason}。重新打开开关即可恢复。</div>}
          <div className="lbl" style={{ lineHeight: 1.6 }}>自动私信可能导致抖音号被限流或封禁，开启即表示你已了解该风险。</div>
        </div>
        <div className="card" style={{ flex: '1 1 320px', display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div style={{ fontWeight: 600 }}>报价库</div>
          {prices.map((p) => (
            <div key={p.id} className="kv"><span>{p.question}</span><span><strong>{p.answer}</strong> <button className="btn2" style={{ minHeight: 32, padding: '4px 8px' }} onClick={() => delPrice(p.id)} aria-label={'删除 ' + p.question}>删除</button></span></div>
          ))}
          {!prices.length && <div className="lbl">还没有口径。客户问到时 AI 会先来问你。</div>}
          <input className="input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="问题，如：杭州注册公司多少钱" aria-label="问题" />
          <input className="input" value={a} onChange={(e) => setA(e.target.value)} placeholder="你的口径，如：500 元，地址费按区另算" aria-label="口径" />
          <button className="btn" onClick={addPrice}>添加</button>
          <div className="lbl">没有口径的问题，AI 会先问你，不会自己报价。</div>
        </div>
      </div>
    </>
  )
}
