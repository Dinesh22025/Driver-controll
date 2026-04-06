import { useState } from 'react'
import api from './api'

export default function SettingsPage({ user, onUserUpdate }) {
  const [form,   setForm]   = useState({ language: user.language, alertVolume: user.alertVolume, theme: user.theme })
  const [status, setStatus] = useState('')

  const save = async () => {
    try {
      const { data } = await api.put('/api/settings', form)
      onUserUpdate(data.user)
      setStatus('saved')
      setTimeout(() => setStatus(''), 3000)
    } catch {
      setStatus('error')
    }
  }

  return (
    <div>
      <div className="page-header">
        <h2>Settings</h2>
        <p>Manage your preferences and account configuration</p>
      </div>

      <div className="settings-layout">
        {/* Preferences */}
        <div className="settings-section">
          <h3>🌐 Preferences</h3>

          <div className="field">
            <label>Language</label>
            <select value={form.language} onChange={e => setForm({ ...form, language: e.target.value })}>
              <option value="en">🇺🇸 English</option>
              <option value="es">🇪🇸 Spanish</option>
              <option value="fr">🇫🇷 French</option>
              <option value="hi">🇮🇳 Hindi</option>
              <option value="ar">🇸🇦 Arabic</option>
            </select>
          </div>

          <div className="field">
            <label>Theme</label>
            <select value={form.theme} onChange={e => setForm({ ...form, theme: e.target.value })}>
              <option value="dark">🌙 Dark</option>
              <option value="light">☀️ Light</option>
            </select>
          </div>

          <div className="field">
            <label>Alert Volume</label>
            <div className="range-row">
              <input
                type="range"
                min="10"
                max="100"
                value={form.alertVolume}
                onChange={e => setForm({ ...form, alertVolume: Number(e.target.value) })}
                style={{ flex: 1 }}
              />
              <span className="range-val">{form.alertVolume}%</span>
            </div>
          </div>

          <div className="save-row">
            <button className="btn-save" onClick={save}>Save Changes</button>
            {status === 'saved' && <span className="save-status">✅ Saved successfully</span>}
            {status === 'error' && <span style={{ color: 'var(--danger)', fontSize: 12 }}>❌ Save failed</span>}
          </div>
        </div>

        {/* Account Info */}
        <div className="settings-section">
          <h3>👤 Account</h3>

          {[
            { label: 'Full Name',  value: user.name },
            { label: 'Email',      value: user.email },
            { label: 'Driver ID',  value: user.driverId },
          ].map(f => (
            <div className="field" key={f.label}>
              <label>{f.label}</label>
              <div style={{
                padding: '10px 12px',
                background: 'var(--surface-2)',
                border: '1px solid var(--border)',
                borderRadius: 'var(--radius)',
                fontSize: 13,
                color: 'var(--text-muted)',
                fontFamily: f.label === 'Driver ID' ? 'monospace' : 'inherit',
              }}>
                {f.value}
              </div>
            </div>
          ))}
        </div>

        {/* Detection Thresholds (info) */}
        <div className="settings-section" style={{ gridColumn: '1 / -1' }}>
          <h3>🎯 Detection Thresholds</h3>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 12 }}>
            {[
              { label: 'EAR Drowsy Threshold',   value: '< 0.26' },
              { label: 'EAR Sleeping Threshold',  value: '< 0.21' },
              { label: 'MAR Yawn Threshold',      value: '> 0.55' },
              { label: 'Drowsy Frames Required',  value: '3 frames' },
              { label: 'Sleeping Frames Required',value: '5 frames' },
              { label: 'Recovery Frames',         value: '4 frames' },
            ].map(t => (
              <div key={t.label} style={{
                background: 'var(--surface-2)',
                border: '1px solid var(--border)',
                borderRadius: 'var(--radius)',
                padding: '12px 14px',
              }}>
                <div style={{ fontSize: 10, textTransform: 'uppercase', letterSpacing: '0.6px', color: 'var(--text-dim)', fontWeight: 600, marginBottom: 4 }}>
                  {t.label}
                </div>
                <div style={{ fontSize: 15, fontWeight: 700, color: 'var(--primary)', fontFamily: 'monospace' }}>
                  {t.value}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
