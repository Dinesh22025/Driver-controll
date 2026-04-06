import { useEffect, useState } from 'react'
import api, { setToken } from './api'
import AuthPage from './authpage'
import DashboardPage from './dashboard'
import HistoryPage from './historypage'
import SettingsPage from './settingspage'
import '../style.css'

const TABS = [
  { id: 'dashboard', label: 'Dashboard', icon: '🎯' },
  { id: 'history',   label: 'History',   icon: '📋' },
  { id: 'settings',  label: 'Settings',  icon: '⚙️' },
]

export default function App() {
  const [user,    setUser]    = useState(null)
  const [tab,     setTab]     = useState('dashboard')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let cancelled = false

    const bootstrap = async () => {
      try {
        const token = localStorage.getItem('token')
        if (!token) return
        const { data } = await api.get('/api/me')
        if (!cancelled) setUser(data.user)
      } catch {
        // invalid / expired token — clear it silently
        try { setToken(null) } catch {}
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    bootstrap()
    return () => { cancelled = true }
  }, [])

  // If no stored token, skip loading immediately
  useEffect(() => {
    if (!localStorage.getItem('token')) setLoading(false)
  }, [])

  const handleAuth = (token, authUser) => {
    setToken(token)
    setUser(authUser)
  }

  const logout = () => {
    setToken(null)
    setUser(null)
  }

  if (loading) {
    return (
      <div style={{
        minHeight: '100vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        background: '#060d1a',
      }}>
        <div style={{ textAlign: 'center', color: '#7a90b0', fontFamily: 'Inter, sans-serif' }}>
          <div style={{ fontSize: 36, marginBottom: 12 }}>🚗</div>
          <div style={{ fontSize: 14 }}>Loading…</div>
        </div>
      </div>
    )
  }

  if (!user) return <AuthPage onAuthenticated={handleAuth} />

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="sidebar-logo">
          <div className="logo-icon">🚗</div>
          <h1>Driver AI<br />Co-Pilot</h1>
          <span>Monitoring System v1.0</span>
        </div>

        <nav className="sidebar-nav">
          {TABS.map(t => (
            <button
              key={t.id}
              className={tab === t.id ? 'active' : ''}
              onClick={() => setTab(t.id)}
            >
              <span className="nav-icon">{t.icon}</span>
              {t.label}
            </button>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div className="driver-badge">
            <div className="label">Driver ID</div>
            <div className="value">{user.driverId}</div>
          </div>
          <button className="btn-logout" onClick={logout}>
            <span>🚪</span> Sign Out
          </button>
        </div>
      </aside>

      <main className="content">
        {tab === 'dashboard' && <DashboardPage user={user} />}
        {tab === 'history'   && <HistoryPage />}
        {tab === 'settings'  && <SettingsPage user={user} onUserUpdate={setUser} />}
      </main>
    </div>
  )
}
