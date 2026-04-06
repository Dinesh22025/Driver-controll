import { useEffect, useState } from 'react'
import api from './api'

const ICONS = { sleeping:'💤', drowsy:'😴', tired:'😪', yawning:'🥱', distracted:'👀' }

export default function HistoryPage() {
  const [history, setHistory] = useState([])
  const [meta,    setMeta]    = useState({ total: 0, limit: 200, overLimit: false })
  const [loading, setLoading] = useState(true)

  const load = async () => {
    try {
      setLoading(true)
      const { data } = await api.get('/api/history')
      setHistory(data.items)
      setMeta({ total: data.total, limit: data.limit, overLimit: data.overLimit })
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    const t = setInterval(load, 10000)
    return () => clearInterval(t)
  }, [])

  const clear = async () => {
    if (!confirm('Clear all detection history?')) return
    await api.delete('/api/history/clear')
    load()
  }

  // Stats
  const counts = history.reduce((acc, e) => { acc[e.eventType] = (acc[e.eventType] || 0) + 1; return acc }, {})

  return (
    <div>
      <div className="page-header">
        <h2>Detection History</h2>
        <p>All recorded fatigue and distraction events</p>
      </div>

      {/* Stat Cards */}
      <div className="history-stats">
        {[
          { key: 'total',      label: 'Total Alerts', val: meta.total,              color: 'var(--primary)' },
          { key: 'sleeping',   label: 'Sleeping',     val: counts.sleeping   || 0,  color: '#ff6b6b' },
          { key: 'drowsy',     label: 'Drowsy',       val: counts.drowsy     || 0,  color: 'var(--danger)' },
          { key: 'tired',      label: 'Tired',        val: counts.tired      || 0,  color: 'var(--orange)' },
          { key: 'yawning',    label: 'Yawning',      val: counts.yawning    || 0,  color: 'var(--warning)' },
          { key: 'distracted', label: 'Distracted',   val: counts.distracted || 0,  color: '#c084fc' },
        ].map(s => (
          <div className="stat-card" key={s.key}>
            <div className="stat-num" style={{ color: s.color }}>{s.val}</div>
            <div className="stat-label">{s.label}</div>
          </div>
        ))}
      </div>

      {/* Actions */}
      <div style={{ display: 'flex', gap: 10, marginBottom: 16, alignItems: 'center' }}>
        <button className="btn" onClick={load}>🔄 Refresh</button>
        <button className="btn btn-danger" onClick={clear}>🗑 Clear All</button>
        {meta.overLimit && <span className="warning">⚠️ History limit reached ({meta.limit})</span>}
      </div>

      {/* Table */}
      {loading ? (
        <div className="banner info">⏳ Loading history…</div>
      ) : history.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon">📋</div>
          <p>No alert events recorded yet.<br/>Start monitoring to see detection history.</p>
        </div>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Event</th>
                <th>Confidence</th>
                <th>EAR / MAR</th>
                <th>Head / Gaze</th>
                <th>Timestamp</th>
              </tr>
            </thead>
            <tbody>
              {history.map(item => (
                <tr key={item.id}>
                  <td>
                    <span className={`event-chip ${item.eventType}`}>
                      {ICONS[item.eventType] || '⚠️'} {item.eventType}
                    </span>
                  </td>
                  <td>
                    <div className="conf-bar">
                      <div className="conf-bar-track">
                        <div className="conf-bar-fill" style={{ width: `${item.confidence * 100}%` }} />
                      </div>
                      <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                        {(item.confidence * 100).toFixed(0)}%
                      </span>
                    </div>
                  </td>
                  <td style={{ fontFamily: 'monospace', fontSize: 12 }}>
                    {item.meta?.ear ?? '—'} / {item.meta?.mar ?? '—'}
                  </td>
                  <td style={{ fontSize: 12 }}>
                    {item.meta?.head_tilt ?? 0}° / {item.meta?.gaze_offset ?? 0}%
                  </td>
                  <td style={{ fontSize: 12, whiteSpace: 'nowrap' }}>
                    {new Date(item.timestamp).toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
