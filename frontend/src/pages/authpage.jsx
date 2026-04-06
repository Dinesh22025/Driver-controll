import { useState } from 'react'
import api from './api'

export default function AuthPage({ onAuthenticated }) {
  const [isSignup, setIsSignup] = useState(false)
  const [form,     setForm]     = useState({ name: '', email: '', password: '' })
  const [error,    setError]    = useState('')
  const [loading,  setLoading]  = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setError(''); setLoading(true)
    try {
      const endpoint = isSignup ? '/api/auth/signup' : '/api/auth/login'
      const payload  = isSignup ? form : { email: form.email, password: form.password }
      const { data } = await api.post(endpoint, payload)
      onAuthenticated(data.token, data.user)
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Authentication failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="auth-wrapper">
      <form className="auth-card" onSubmit={submit}>
        <div className="auth-logo">🚗</div>
        <h2>{isSignup ? 'Create Account' : 'Welcome Back'}</h2>
        <p className="auth-sub">
          {isSignup ? 'Sign up to start monitoring your drive' : 'Sign in to your Driver AI Co-Pilot'}
        </p>

        {isSignup && (
          <div className="form-group">
            <label>Full Name</label>
            <input
              placeholder="John Doe"
              value={form.name}
              onChange={e => setForm({ ...form, name: e.target.value })}
              required
            />
          </div>
        )}

        <div className="form-group">
          <label>Email Address</label>
          <input
            type="email"
            placeholder="you@example.com"
            value={form.email}
            onChange={e => setForm({ ...form, email: e.target.value })}
            required
          />
        </div>

        <div className="form-group">
          <label>Password</label>
          <input
            type="password"
            placeholder="••••••••"
            value={form.password}
            onChange={e => setForm({ ...form, password: e.target.value })}
            required
          />
        </div>

        {error && <p className="error">⚠️ {error}</p>}

        <button type="submit" className="btn-primary" disabled={loading}>
          {loading ? 'Please wait…' : isSignup ? 'Create Account' : 'Sign In'}
        </button>

        <p className="auth-switch">
          {isSignup ? 'Already have an account? ' : "Don't have an account? "}
          <button type="button" className="link" onClick={() => { setIsSignup(s => !s); setError('') }}>
            {isSignup ? 'Sign In' : 'Sign Up'}
          </button>
        </p>
      </form>
    </div>
  )
}
