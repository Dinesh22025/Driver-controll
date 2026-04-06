import { useEffect, useRef, useState } from 'react'
import api from './api'

const STATUS_ICONS = {
  focused:          '✅',
  drowsy:           '😴',
  sleeping:         '💤',
  tired:            '😪',
  distracted:       '👀',
  no_face_detected: '📷',
  error:            '⚠️',
}

const STATUS_LABELS = {
  focused:          'Focused',
  drowsy:           'Drowsy',
  sleeping:         'Sleeping!',
  tired:            'Tired',
  distracted:       'Distracted',
  no_face_detected: 'No Face',
  error:            'Error',
}

export default function DashboardPage() {
  const videoRef    = useRef(null)
  const canvasRef   = useRef(null)
  const streamRef   = useRef(null)
  const audioCtxRef = useRef(null)
  const alertIntRef = useRef(null)
  const analysisInt = useRef(null)
  const lastStatusRef = useRef(null)

  const [analysis,      setAnalysis]      = useState(null)
  const [alert,         setAlert]         = useState(null)
  const [isAlertActive, setIsAlertActive] = useState(false)
  const [cameraError,   setCameraError]   = useState(null)
  const [analysisError, setAnalysisError] = useState(null)
  const [cameraReady,   setCameraReady]   = useState(false)
  const [sessionSecs,   setSessionSecs]   = useState(0)
  const [fps,           setFps]           = useState(0)

  // Session timer
  useEffect(() => {
    const t = setInterval(() => setSessionSecs(s => s + 1), 1000)
    return () => clearInterval(t)
  }, [])

  const fmtTime = s =>
    `${String(Math.floor(s / 3600)).padStart(2, '0')}:${String(Math.floor((s % 3600) / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`

  // Camera initialization
  useEffect(() => {
    let mounted = true
    navigator.mediaDevices
      .getUserMedia({ 
        video: { 
          width: { ideal: 1280 }, 
          height: { ideal: 720 }, 
          facingMode: 'user' 
        } 
      })
      .then(stream => {
        if (!mounted) { 
          stream.getTracks().forEach(t => t.stop())
          return 
        }
        streamRef.current = stream
        const v = videoRef.current
        if (v) {
          v.srcObject = stream
          v.onloadedmetadata = () =>
            v.play()
              .then(() => { 
                setCameraReady(true)
                setCameraError(null)
                console.log('✅ Camera ready')
              })
              .catch(e => {
                console.error('❌ Play error:', e)
                setCameraError(e.message)
              })
        }
      })
      .catch(e => { 
        if (mounted) {
          console.error('❌ Camera error:', e)
          setCameraError(e.message)
        }
      })
    
    return () => {
      mounted = false
      streamRef.current?.getTracks().forEach(t => t.stop())
    }
  }, [])

  // Beep sound
  const beep = (freq = 1000) => {
    try {
      if (!audioCtxRef.current)
        audioCtxRef.current = new (window.AudioContext || window.webkitAudioContext)()
      const ctx  = audioCtxRef.current
      const osc  = ctx.createOscillator()
      const gain = ctx.createGain()
      osc.connect(gain)
      gain.connect(ctx.destination)
      osc.frequency.setValueAtTime(freq, ctx.currentTime)
      gain.gain.setValueAtTime(0.6, ctx.currentTime)
      gain.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + 0.35)
      osc.start()
      osc.stop(ctx.currentTime + 0.35)
    } catch (e) {
      console.error('Beep error:', e)
    }
  }

  // Start alert with beeping
  const startAlert = (type) => {
    if (alertIntRef.current) {
      clearInterval(alertIntRef.current)
    }
    
    setIsAlertActive(true)
    console.log(`🚨 ALERT STARTED: ${type}`)
    
    // Beep immediately
    beep(type === 'sleeping' ? 1400 : 1000)
    
    // Repeat beeping based on type
    const intervals = { 
      sleeping: 200, 
      drowsy: 400, 
      tired: 500, 
      distracted: 500 
    }
    
    alertIntRef.current = setInterval(
      () => beep(type === 'sleeping' ? 1400 : 1000),
      intervals[type] || 500
    )
  }

  // Stop alert
  const stopAlert = () => {
    if (alertIntRef.current) {
      clearInterval(alertIntRef.current)
      alertIntRef.current = null
    }
    setIsAlertActive(false)
    console.log('✅ Alert stopped')
  }

  // Continuous frame capture and analysis loop
  useEffect(() => {
    if (!cameraReady) return

    let frameCount = 0
    let lastFpsTime = Date.now()

    const run = async () => {
      const v = videoRef.current
      const c = canvasRef.current
      if (!v || !c) return
      if (v.readyState < 2 || v.videoWidth === 0) return

      // Draw frame to canvas
      const ctx = c.getContext('2d')
      c.width  = v.videoWidth
      c.height = v.videoHeight
      ctx.drawImage(v, 0, 0)
      
      // Convert to base64
      const frame = c.toDataURL('image/jpeg', 0.75)

      try {
        // Send frame to backend for analysis
        const { data } = await api.post('/api/monitor/analyze', { frame })
        
        // Update UI with analysis results
        setAnalysis(data.analysis)
        setAlert(data.alert)
        setAnalysisError(null)

        const currentStatus = data.analysis.status
        const wasAlertActive = lastStatusRef.current && 
          ['sleeping', 'drowsy', 'tired', 'distracted'].includes(lastStatusRef.current)
        const isAlertActive = ['sleeping', 'drowsy', 'tired', 'distracted'].includes(currentStatus)

        // Log for debugging
        console.log(`📊 Frame ${frameCount}: status=${currentStatus}, ear=${data.analysis.ear.toFixed(3)}, gaze=${data.analysis.gaze_offset.toFixed(2)}%, alert=${data.alert.active}`)

        // Handle alerts - trigger when status CHANGES
        if (currentStatus !== lastStatusRef.current) {
          console.log(`⚠️ STATUS CHANGED: ${lastStatusRef.current} → ${currentStatus}`)
          
          if (isAlertActive) {
            // New alert status
            console.log(`🔔 Starting alert for: ${currentStatus}`)
            startAlert(currentStatus)
          } else if (wasAlertActive && currentStatus === 'focused') {
            // Alert stopped - driver is focused
            console.log(`✅ Stopping alert - driver is focused`)
            stopAlert()
          }
          
          lastStatusRef.current = currentStatus
        }

        // Calculate FPS
        frameCount++
        const now = Date.now()
        if (now - lastFpsTime >= 1000) {
          setFps(frameCount)
          frameCount = 0
          lastFpsTime = now
        }

      } catch (e) {
        console.error('❌ Analysis error:', e)
        setAnalysisError(e.response?.data?.detail || e.message || 'Backend error')
      }
    }

    // Run analysis every 400ms (2.5 FPS for real-time feel)
    analysisInt.current = setInterval(run, 400)
    
    return () => {
      if (analysisInt.current) clearInterval(analysisInt.current)
      stopAlert()
    }
  }, [cameraReady])

  const status = analysis?.status || 'initializing'
  const conf   = analysis?.confidence ?? 0

  return (
    <div>
      <div className="page-header">
        <h2>Live Monitoring Dashboard</h2>
        <p>Real-time driver fatigue and distraction detection • FPS: {fps}</p>
      </div>

      <div className="dashboard-grid">
        {/* Left — Video */}
        <div>
          <div className="video-wrapper">
            <video ref={videoRef} autoPlay playsInline muted className="video" />
            <canvas ref={canvasRef} style={{ display: 'none' }} />
            <div className="video-overlay">
              <div className="rec-dot" />
              <span className="rec-label">Live</span>
            </div>
            {analysis && (
              <div
                className="video-status-badge"
                style={{
                  background: isAlertActive ? 'rgba(220,38,38,0.85)' : 'rgba(0,0,0,0.65)',
                  color: '#fff',
                }}
              >
                {STATUS_ICONS[status]} {STATUS_LABELS[status] || status}
              </div>
            )}
          </div>

          {cameraError && (
            <div className="banner error" style={{ marginTop: 12 }}>
              📷 Camera error: {cameraError}
            </div>
          )}
          {analysisError && (
            <div className="banner warning" style={{ marginTop: 8 }}>
              ⚠️ Analysis: {analysisError}
            </div>
          )}
        </div>

        {/* Right — Status Panel */}
        <div className="status-panel">
          {/* Status Hero */}
          <div className="status-hero">
            <div className="status-label">Driver Status</div>
            <div className={`status-badge ${status}`}>
              <span>{STATUS_ICONS[status] || '⚪'}</span>
              {STATUS_LABELS[status] || 'Initializing…'}
            </div>
            <div className="confidence-bar-wrap">
              <div className="bar-label">
                <span>Confidence</span>
                <span>{(conf * 100).toFixed(1)}%</span>
              </div>
              <div className="confidence-bar">
                <div className="confidence-bar-fill" style={{ width: `${conf * 100}%` }} />
              </div>
            </div>
          </div>

          {/* Metric Cards */}
          <div className="metrics-grid">
            {[
              { label: 'EAR',        value: analysis?.ear         ?? '—', unit: 'ratio' },
              { label: 'MAR',        value: analysis?.mar         ?? '—', unit: 'ratio' },
              { label: 'Head Tilt',  value: analysis?.head_tilt   ?? '—', unit: '°'     },
              { label: 'Gaze Offset',value: analysis?.gaze_offset ?? '—', unit: '%'     },
              { label: 'Faces',      value: analysis?.faces       ?? '—', unit: ''      },
              { label: 'Session',    value: fmtTime(sessionSecs),          unit: ''      },
            ].map(m => (
              <div className="metric-card" key={m.label}>
                <div className="m-label">{m.label}</div>
                <div className="m-value">
                  {typeof m.value === 'number' ? m.value.toFixed(3) : m.value}
                  {m.unit && <span className="m-unit">{m.unit}</span>}
                </div>
              </div>
            ))}
          </div>

          {/* Alert Banner */}
          {isAlertActive && alert && (
            <div className="alert-banner">
              <div className="alert-icon">🚨</div>
              <div>
                <div className="alert-title">ALERT ACTIVE</div>
                <div className="alert-msg">{alert.message}</div>
              </div>
            </div>
          )}

          {!cameraReady && !cameraError && (
            <div className="banner info">⏳ Initializing camera…</div>
          )}
        </div>
      </div>
    </div>
  )
}
