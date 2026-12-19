import React, { useEffect, useState } from 'react'
import { api } from '../api.js'

const DY = { active: '有效', expired: '已失效', none: '未授权', failed: '授权失败', need_code: '等待验证码', need_qr: '等待扫码', starting: '授权中' }

export default function Dashboard() {
  const [d, setD] = useState(null)
  useEffect(() => {
    const load = () => api('/dashboard').then(setD).catch(() => {})
    load()
    const t = setInterval(load, 30000)
    return () => clearInterval(t)
  }, [])
  if (!d) return <h1>数据看板</h1>

  const base = Math.max(d.qualified, 1)
  const funnel = [['高意向', d.qualified], ['已私信', d.dm_ok], ['回复', d.replied], ['已留资', d.contact]]
  const h = d.health

  return (
    <>
      <h1>数据看板 · 近 7 天</h1>
      <div className="kpis">
        <Kpi k="采集线索" v={d.leads_total} />
        <Kpi k="高意向" v={d.qualified} />
        <Kpi k="私信成功 / 失败" v={`${d.dm_ok} / ${d.dm_fail}`} />
        <Kpi k="回复" v={d.replied} />
        <Kpi k="已留资" v={d.contact} color="#1D4ED8" />
      </div>
      <div className="row" style={{ alignItems: 'stretch', gap: 16 }}>
        <div className="card" style={{ flex: '2 1 420px', display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div style={{ fontWeight: 600 }}>转化漏斗</div>
          {funnel.map(([label, n]) => (
            <div key={label} className="row" style={{ flexWrap: 'nowrap' }}>
              <div style={{ width: 72, fontSize: 13, color: '#3D4350' }}>{label}</div>
              <div className="bar-bg"><div className="bar" style={{ width: Math.max(2, (n / base) * 100) + '%' }} /></div>
              <div style={{ width: 96, fontSize: 13, textAlign: 'right' }}>{n}{label !== '高意向' && `（${Math.round((n / base) * 100)}%）`}</div>
            </div>
          ))}
        </div>
        <div className="card" style={{ flex: '1 1 280px', display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div style={{ fontWeight: 600 }}>任务健康</div>
          <div className="kv"><span>抖音登录</span><strong style={{ color: h.douyin_status === 'active' ? '#166534' : '#B42318' }}>{DY[h.douyin_status] || h.douyin_status}</strong></div>
          <div className="kv"><span>采集任务</span><strong style={{ color: h.collect_running ? '#166534' : '#B45309' }}>{h.collect_running ? '运行中' : '最近 1 小时无成功采集'}</strong></div>
          <div className="kv"><span>私信成功率</span><strong>{d.dm_success_rate == null ? '-' : d.dm_success_rate + '%'}</strong></div>
          <div className="kv"><span>待核验线索</span><strong>{d.unscreened}</strong></div>
          {h.last_collect_detail && <div className="lbl">最近一次采集：{h.last_collect_detail}</div>}
          {h.paused_reason && <div className="card ask" style={{ padding: 12, fontSize: 13 }}>自动私信已暂停：{h.paused_reason}</div>}
        </div>
      </div>
    </>
  )
}

function Kpi({ k, v, color }) {
  return <div className="card" style={{ padding: 16 }}><div className="lbl">{k}</div><div className="kpi" style={{ color }}>{v}</div></div>
}
