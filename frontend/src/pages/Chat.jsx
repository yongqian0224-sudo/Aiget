import React, { useEffect, useRef, useState } from 'react'
import { api } from '../api.js'

export default function Chat({ goLeads }) {
  const [msgs, setMsgs] = useState([])
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const last = useRef(0)
  const bottom = useRef(null)

  const load = async () => {
    const list = await api('/messages?after=' + last.current).catch(() => [])
    if (list && list.length) {
      last.current = list[list.length - 1].id
      setMsgs((m) => [...m, ...list])
      setTimeout(() => bottom.current?.scrollIntoView({ behavior: 'smooth' }), 50)
    }
  }
  useEffect(() => {
    load()
    const t = setInterval(load, 5000)
    return () => clearInterval(t)
  }, [])

  const send = async () => {
    if (!text.trim() || busy) return
    setBusy(true); setErr('')
    try {
      await api('/messages', { method: 'POST', body: { text } })
      setText('')
      await load()
    } catch (e) { setErr(e.message) }
    setBusy(false)
  }

  return (
    <>
      <h1>说说你的生意，我帮你找客户</h1>
      <div className="chat">
        {msgs.map((m) => <Msg key={m.id} m={m} reload={load} goLeads={goLeads} />)}
        {busy && <div className="lbl">正在整理客户画像…</div>}
        <div ref={bottom} />
      </div>
      {err && <div className="err">{err}</div>}
      <div className="card composer">
        <label htmlFor="msg" style={{ position: 'absolute', left: -9999 }}>输入消息</label>
        <input id="msg" className="input" style={{ border: 'none' }} value={text}
          onChange={(e) => setText(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && send()}
          placeholder="跟我说你想找谁，或问“现在进度怎么样”" />
        <button className="btn" onClick={send} disabled={busy}>发送</button>
      </div>
    </>
  )
}

function Msg({ m, reload, goLeads }) {
  if (m.role === 'user') return <div className="bubble-me">{m.text}</div>
  if (m.kind === 'notice') return <div className="notice">{m.text}</div>
  if (m.kind === 'persona_card') return <PersonaCard m={m} reload={reload} />
  if (m.kind === 'auth_card') return <AuthCard m={m} />
  if (m.kind === 'lead_card') return <LeadCard m={m} goLeads={goLeads} />
  if (m.kind === 'price_ask') return <PriceAsk m={m} reload={reload} />
  return <div className="card bubble-ai">{m.text}</div>
}

function PersonaCard({ m, reload }) {
  const [p, setP] = useState(m.payload.persona)
  const [edit, setEdit] = useState(false)
  const [done, setDone] = useState(p.confirmed)
  const [kw, setKw] = useState(p.keywords.join('，'))
  const [regions, setRegions] = useState(p.regions.join('，'))

  const save = async () => {
    const split = (s) => s.split(/[，,\s]+/).filter(Boolean)
    setP(await api('/personas/' + p.id, { method: 'PUT', body: { keywords: split(kw), regions: split(regions) } }))
    setEdit(false)
  }
  const confirm = async () => {
    await api('/personas/' + p.id + '/confirm', { method: 'POST' })
    setDone(true)
    reload()
  }

  return (
    <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 14, maxWidth: 640 }}>
      <div style={{ fontWeight: 600, fontSize: 16 }}>{m.text || '客户画像'}</div>
      <div className="grid2">
        <Item k="业务" v={p.business} />
        <Item k="客户类型" v={p.customer_type} />
        <Item k="地区（硬条件）" v={p.regions.join('、') || '不限'} />
        <Item k="业务模块" v={p.modules.join(' · ')} />
        <Item k="排除" v={p.exclude} />
      </div>
      {edit ? (
        <>
          <label className="field">地区（逗号分隔）<input className="input" value={regions} onChange={(e) => setRegions(e.target.value)} /></label>
          <label className="field">抖音搜索词（逗号分隔）<textarea className="input" rows={3} value={kw} onChange={(e) => setKw(e.target.value)} /></label>
          <div className="row"><button className="btn" onClick={save}>保存</button><button className="btn2" onClick={() => setEdit(false)}>取消</button></div>
        </>
      ) : (
        <div>
          <div className="lbl" style={{ marginBottom: 8 }}>抖音搜索词</div>
          <div className="row" style={{ gap: 8 }}>{p.keywords.map((k) => <span key={k} className="chip">{k}</span>)}</div>
        </div>
      )}
      {done ? <div className="ok">已确认</div> : !edit && (
        <div className="row">
          <button className="btn" onClick={confirm}>确认，开始找客户</button>
          <button className="btn2" onClick={() => setEdit(true)}>修改画像</button>
        </div>
      )}
    </div>
  )
}

function Item({ k, v }) {
  return <div><div className="lbl">{k}</div><div style={{ fontSize: 14, marginTop: 4 }}>{v || '-'}</div></div>
}

function AuthCard({ m }) {
  const [st, setSt] = useState(null)
  const [phone, setPhone] = useState('')
  const [code, setCode] = useState('')
  const [err, setErr] = useState('')

  const poll = () => api('/douyin/status').then(setSt).catch(() => {})
  useEffect(() => {
    poll()
    const t = setInterval(poll, 3000)
    return () => clearInterval(t)
  }, [])

  const start = async () => {
    setErr('')
    try { await api('/douyin/login', { method: 'POST', body: { phone } }); poll() } catch (e) { setErr(e.message) }
  }
  const submit = async () => {
    setErr('')
    try { await api('/douyin/code', { method: 'POST', body: { code } }); setCode('') } catch (e) { setErr(e.message) }
  }

  const s = st?.status
  if (s === 'active') return <div className="notice">抖音号「{st.nickname || '已授权'}」已授权</div>
  return (
    <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 12, maxWidth: 520 }}>
      <div style={{ fontWeight: 600, fontSize: 16 }}>授权你的抖音号</div>
      <p className="muted" style={{ margin: 0 }}>{m.text}</p>
      {st?.note && <div className="lbl">状态：{st.note}</div>}
      {(!s || ['none', 'failed', 'expired'].includes(s)) && (
        <>
          <label className="field">抖音绑定的手机号
            <input className="input" type="tel" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="请输入手机号" />
          </label>
          <button className="btn" onClick={start}>发送抖音验证码</button>
        </>
      )}
      {s === 'starting' && <div className="lbl">正在打开抖音登录页，大约 10–20 秒…</div>}
      {s === 'need_code' && (
        <>
          <label className="field">抖音发给你的验证码
            <input className="input" value={code} onChange={(e) => setCode(e.target.value)} placeholder="验证码" />
          </label>
          <button className="btn" onClick={submit}>完成授权</button>
        </>
      )}
      {s === 'need_qr' && st.qr_image && (
        <img alt="抖音人脸验证二维码，请用抖音 App 扫码" src={'data:image/png;base64,' + st.qr_image}
          style={{ width: '100%', borderRadius: 8, border: '1px solid #E3E6EB' }} />
      )}
      {err && <div className="err">{err}</div>}
    </div>
  )
}

function LeadCard({ m, goLeads }) {
  const l = m.lead
  const [fb, setFb] = useState('')
  if (!l) return null
  const mark = async (good) => {
    await api(`/leads/${l.id}/feedback`, { method: 'POST', body: { good } })
    setFb(good ? '已标记符合，会按这个方向多找类似客户' : '已标记不太合适，不会自动私信这位')
  }
  return (
    <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 12, maxWidth: 640, borderColor: '#BFCDF5' }}>
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <div><div style={{ fontWeight: 600 }}>{l.name}</div><div className="lbl">抖音评论 · {l.ip && 'IP ' + l.ip}</div></div>
        <span className="chip" style={{ background: '#1D4ED8', color: '#fff' }}>意向 {l.score} 分</span>
      </div>
      <blockquote style={{ margin: 0, padding: '12px 14px', background: '#F5F6F8', borderRadius: 8, fontSize: 15 }}>「{l.quote}」</blockquote>
      <div className="lbl">来源视频：{l.source_title || '-'}</div>
      <div className="row" style={{ gap: 8 }}>
        {l.module && <span className="chip">{l.module}</span>}
        {l.city && <span className="chip">{l.city}</span>}
      </div>
      <p className="muted" style={{ margin: 0 }}><strong>推荐理由：</strong>{l.reason}</p>
      <div className="row">
        <button className="btn" onClick={() => mark(true)}>符合</button>
        <button className="btn2" onClick={() => mark(false)}>不太合适</button>
        <a href={l.source_url} target="_blank" rel="noreferrer">查看原视频</a>
        <a href={l.author_url} target="_blank" rel="noreferrer">作者主页</a>
      </div>
      {fb && <div className="ok">{fb}</div>}
      <div className="lbl" style={{ borderTop: '1px solid #EEF0F3', paddingTop: 10 }}>
        自动触达开启时，推送后一段时间内没标记“不太合适”，就会用你的抖音号自动私信。
        <a href="#" onClick={(e) => { e.preventDefault(); goLeads() }}> 查看全部线索</a>
      </div>
    </div>
  )
}

function PriceAsk({ m, reload }) {
  const p = m.payload
  const [ans, setAns] = useState('')
  const [done, setDone] = useState(p.answered)
  const [err, setErr] = useState('')
  const submit = async () => {
    setErr('')
    try { await api(`/price_ask/${m.id}/answer`, { method: 'POST', body: { answer: ans } }); setDone(true); reload() } catch (e) { setErr(e.message) }
  }
  return (
    <div className="card ask" style={{ display: 'flex', flexDirection: 'column', gap: 12, maxWidth: 640 }}>
      <div style={{ fontWeight: 600, fontSize: 15 }}>需要你确认</div>
      <p style={{ margin: 0, fontSize: 14, lineHeight: 1.6 }}>「{p.name}」说：<strong>「{p.customer_said}」</strong></p>
      <p className="muted" style={{ margin: 0 }}>要问你的：{p.question}。你回复后我会记入报价库，下次直接用。</p>
      {done ? <div className="ok">已回答：{p.answer || ans}</div> : (
        <div className="row">
          <input className="input" style={{ flex: '1 1 260px', width: 'auto' }} value={ans} onChange={(e) => setAns(e.target.value)} placeholder="你的回答" />
          <button className="btn" onClick={submit} disabled={!ans.trim()}>发送并记入报价库</button>
        </div>
      )}
      {err && <div className="err">{err}</div>}
    </div>
  )
}
