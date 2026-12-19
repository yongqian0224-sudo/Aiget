import React, { useEffect, useState } from 'react'
import { api, token } from '../api.js'

const FILTERS = [['all', '全部'], ['hi', '高意向'], ['sent', '已触达'], ['contact', '已留资'], ['raw', '待核验']]
const STYLE = {
  contact: { background: '#1D4ED8', color: '#fff' },
  replied: { background: '#E7F6EE', color: '#166534' },
  sent: { background: '#EEF2FF', color: '#1E3A8A' },
}

export default function Leads() {
  const [filter, setFilter] = useState('all')
  const [rows, setRows] = useState([])
  useEffect(() => { api('/leads?filter=' + filter).then(setRows).catch(() => {}) }, [filter])

  const exportCsv = async () => {
    const res = await fetch('/api/leads/export', { headers: { Authorization: 'Bearer ' + token.get() } })
    const url = URL.createObjectURL(await res.blob())
    const a = document.createElement('a')
    a.href = url; a.download = '线索.csv'; a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <>
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <h1>线索库</h1>
        <button className="btn2" onClick={exportCsv}>导出 Excel（CSV）</button>
      </div>
      <div className="row" style={{ gap: 8 }}>
        {FILTERS.map(([id, label]) => (
          <button key={id} onClick={() => setFilter(id)} className={filter === id ? 'btn' : 'btn2'}
            style={{ borderRadius: 999, minHeight: 40, padding: '8px 14px' }}>{label}</button>
        ))}
      </div>
      <div className="card" style={{ padding: 0, overflowX: 'auto' }}>
        <table>
          <thead><tr><th>客户</th><th>原话</th><th>城市</th><th>业务模块</th><th>意向分</th><th>状态</th><th>联系方式</th><th>来源</th></tr></thead>
          <tbody>
            {rows.map((l) => (
              <tr key={l.id}>
                <td style={{ fontWeight: 600, whiteSpace: 'nowrap' }}><a href={l.author_url} target="_blank" rel="noreferrer">{l.name}</a></td>
                <td style={{ color: '#3D4350' }}>{l.quote}</td>
                <td style={{ whiteSpace: 'nowrap' }}>{l.city || l.ip}</td>
                <td style={{ whiteSpace: 'nowrap' }}>{l.module}</td>
                <td style={{ fontWeight: 700, color: '#1D4ED8' }}>{l.score}</td>
                <td><span className="pill" style={STYLE[l.status] || { background: '#F0F2F5', color: '#3D4350' }}>{l.status_cn}</span></td>
                <td style={{ whiteSpace: 'nowrap' }}>{l.contact || '-'}</td>
                <td><a href={l.source_url} target="_blank" rel="noreferrer">视频</a></td>
              </tr>
            ))}
            {!rows.length && <tr><td colSpan={8} className="lbl" style={{ padding: 24 }}>暂无线索</td></tr>}
          </tbody>
        </table>
      </div>
      <div className="lbl">共 {rows.length} 条 · 外地和不符合的线索已自动排除</div>
    </>
  )
}
