import { useState, useMemo, useCallback, useEffect } from 'react'
import { useAuth } from '../hooks/useAuth'
import { useApi } from '../hooks/useApi'
import MapView from './MapView'

const Dashboard = () => {
  const { logout } = useAuth()
  const [collapsed, setCollapsed] = useState(true)
  const [selectedId, setSelectedId] = useState(null)
  const [tab, setTab] = useState('dashboard')
  const [error, setError] = useState(null)
  const [chatOpen, setChatOpen] = useState(false)
  const [chatMessages, setChatMessages] = useState([
    { id: 1, text: 'Welcome to AGX9 Support! How can I help you today?', sender: 'bot', time: new Date().toLocaleTimeString() }
  ])
  const [chatInput, setChatInput] = useState('')

  const { request, loading, error: apiError } = useApi()
  const [plantations, setPlantations] = useState([])
  const [meta, setMeta] = useState({ lastSync: null, source: 'Live' })

  useEffect(() => {
    setError(apiError)
  }, [apiError])

  useEffect(() => {
    let cancelled = false
    const load = async () => {
      try {
        const data = await request('/api/plantations')
        if (!cancelled && Array.isArray(data)) {
          setPlantations(data)
          setMeta((m) => ({ ...m, lastSync: new Date().toLocaleTimeString() }))
        }
      } catch {
        // handled by hook
      }
    }
    load()
    return () => {
      cancelled = true
    }
  }, [request])

  const handleSelect = useCallback((id) => {
    setSelectedId(id)
    if (window.innerWidth < 900) setCollapsed(false)
  }, [])

  const handleSendMessage = useCallback(() => {
    if (!chatInput.trim()) return
    
    const userMessage = {
      id: Date.now(),
      text: chatInput,
      sender: 'user',
      time: new Date().toLocaleTimeString()
    }
    
    setChatMessages(prev => [...prev, userMessage])
    setChatInput('')
    
    // Simulate bot response
    setTimeout(() => {
      const botResponse = {
        id: Date.now() + 1,
        text: 'Thank you for your message! Our support team will get back to you shortly.',
        sender: 'bot',
        time: new Date().toLocaleTimeString()
      }
      setChatMessages(prev => [...prev, botResponse])
    }, 1000)
  }, [chatInput])

  const healthDistribution = useMemo(() => {
    if (!plantations.length) return { unhealthy: 0, stressed: 0, moderate: 0, healthy: 0, optimal: 0 }
    return plantations.reduce((acc, p) => {
      const ndvi = Number(p.ndvi) || 0
      if (ndvi < 0.3) acc.unhealthy++
      else if (ndvi < 0.5) acc.stressed++
      else if (ndvi < 0.7) acc.moderate++
      else if (ndvi < 0.85) acc.healthy++
      else acc.optimal++
      return acc
    }, { unhealthy: 0, stressed: 0, moderate: 0, healthy: 0, optimal: 0 })
  }, [plantations])

  const topPerformers = useMemo(() => {
    return [...plantations].sort((a, b) => (Number(b.ndvi) || 0) - (Number(a.ndvi) || 0)).slice(0, 5)
  }, [plantations])

  return (
    <div className="app bi-dashboard">
      <div className="bi-header">
        <div className="bi-brand">
          <div className="bi-logo">
            <span className="bi-logo-text">AGX9</span>
            <span className="bi-logo-badge">BI</span>
          </div>
          <div className="bi-title">
            <h1>Geospatial Analytics Dashboard</h1>
            <p>Real-time NDVI monitoring and plantation performance tracking</p>
          </div>
        </div>
        <div className="bi-controls">
          <div className="bi-refresh-status">
            <span className={`bi-status-indicator ${loading ? 'updating' : 'ready'}`}></span>
            <span className="bi-status-text">{loading ? 'Updating...' : 'Live'}</span>
          </div>
          <button className="bi-btn bi-btn-primary" disabled={loading} onClick={() => request('/api/plantations').then((d) => Array.isArray(d) && setPlantations(d))}>
            Refresh Data
          </button>
          <button className="bi-btn bi-btn-secondary" onClick={logout}>
            Logout
          </button>
        </div>
      </div>

      {/* Chat Widget */}
      <div className={`chat-widget ${chatOpen ? 'open' : ''}`}>
        <button className="chat-toggle" onClick={() => setChatOpen(!chatOpen)}>
          {chatOpen ? '×' : 'Chat'}
        </button>
        {chatOpen && (
          <div className="chat-container">
            <div className="chat-header">
              <h3>AGX9 Support</h3>
              <span className="chat-status">Online</span>
            </div>
            <div className="chat-messages">
              {chatMessages.map(msg => (
                <div key={msg.id} className={`chat-message ${msg.sender}`}>
                  <div className="chat-bubble">
                    <span className="chat-text">{msg.text}</span>
                    <span className="chat-time">{msg.time}</span>
                  </div>
                </div>
              ))}
            </div>
            <div className="chat-input-area">
              <input
                type="text"
                placeholder="Type your message..."
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                onKeyPress={(e) => e.key === 'Enter' && handleSendMessage()}
              />
              <button onClick={handleSendMessage} disabled={!chatInput.trim()}>
                Send
              </button>
            </div>
          </div>
        )}
      </div>

      <div className="bi-kpi-grid">
        <div className="bi-kpi-card">
          <div className="bi-kpi-header">
            <span className="bi-kpi-title">Total Plantations</span>
          </div>
          <div className="bi-kpi-value">{plantations.length}</div>
          <div className="bi-kpi-footer">
            <span className="bi-kpi-trend positive">+0%</span>
            <span className="bi-kpi-label">vs last period</span>
          </div>
        </div>

        <div className="bi-kpi-card">
          <div className="bi-kpi-header">
            <span className="bi-kpi-title">Average NDVI</span>
          </div>
          <div className="bi-kpi-value">
            {plantations.length
              ? (plantations.reduce((sum, p) => sum + (Number(p.ndvi) || 0), 0) / plantations.length).toFixed(3)
              : '—'}
          </div>
          <div className="bi-kpi-footer">
            <span className="bi-kpi-trend positive">+2.3%</span>
            <span className="bi-kpi-label">vs last week</span>
          </div>
        </div>

        <div className="bi-kpi-card">
          <div className="bi-kpi-header">
            <span className="bi-kpi-title">Healthy Plantations</span>
          </div>
          <div className="bi-kpi-value">{healthDistribution.healthy + healthDistribution.optimal}</div>
          <div className="bi-kpi-footer">
            <span className="bi-kpi-trend positive">
              {plantations.length ? Math.round(((healthDistribution.healthy + healthDistribution.optimal) / plantations.length) * 100) : 0}%
            </span>
            <span className="bi-kpi-label">health rate</span>
          </div>
        </div>

        <div className="bi-kpi-card">
          <div className="bi-kpi-header">
            <span className="bi-kpi-title">Critical Alerts</span>
          </div>
          <div className="bi-kpi-value">{healthDistribution.unhealthy + healthDistribution.stressed}</div>
          <div className="bi-kpi-footer">
            <span className="bi-kpi-trend negative">
              {plantations.length ? Math.round(((healthDistribution.unhealthy + healthDistribution.stressed) / plantations.length) * 100) : 0}%
            </span>
            <span className="bi-kpi-label">need attention</span>
          </div>
        </div>
      </div>

      <div className="bi-content-grid">
        <div className="bi-map-section">
          <div className="bi-map-toolbar">
            <div className="bi-map-title">
              <h2>Geospatial Map View</h2>
              <span className="bi-map-subtitle">Real-time plantation monitoring</span>
            </div>
            <div className="bi-map-actions">
              <button className="bi-map-action-btn" onClick={() => setTab('legend')}>
                Legend
              </button>
              <button className="bi-map-action-btn" onClick={() => setTab('filters')}>
                Filters
              </button>
            </div>
          </div>
          <div className="bi-map-wrapper">
            <MapView plantations={plantations} selectedId={selectedId} onSelect={handleSelect} />
          </div>
        </div>

        <div className="bi-sidebar">
          <div className="bi-sidebar-section">
            <div className="bi-sidebar-header">
              <h3>Health Distribution</h3>
            </div>
            <div className="bi-chart-container">
              <div className="bi-bar-chart">
                {Object.entries(healthDistribution).map(([key, value]) => (
                  <div key={key} className="bi-bar-item">
                    <div className="bi-bar-label">{key.charAt(0).toUpperCase() + key.slice(1)}</div>
                    <div className="bi-bar-track">
                      <div 
                        className="bi-bar-fill" 
                        style={{ 
                          width: plantations.length ? `${(value / plantations.length) * 100}%` : '0%',
                          background: key === 'unhealthy' ? '#d94e3f' : 
                                     key === 'stressed' ? '#f2a261' : 
                                     key === 'moderate' ? '#e9c46a' : 
                                     key === 'healthy' ? '#8ab17d' : '#2a9d8f'
                        }}
                      ></div>
                    </div>
                    <div className="bi-bar-value">{value}</div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="bi-sidebar-section">
            <div className="bi-sidebar-header">
              <h3>Top Performers</h3>
            </div>
            <div className="bi-data-table">
              <table>
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>NDVI</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {topPerformers.map(p => (
                    <tr key={p.id} className={selectedId === p.id ? 'selected' : ''} onClick={() => setSelectedId(p.id)}>
                      <td>{p.id}</td>
                      <td>{(Number(p.ndvi) || 0).toFixed(3)}</td>
                      <td>
                        <span className={`bi-status-badge ${
                          (Number(p.ndvi) || 0) >= 0.85 ? 'optimal' :
                          (Number(p.ndvi) || 0) >= 0.7 ? 'healthy' :
                          (Number(p.ndvi) || 0) >= 0.5 ? 'moderate' :
                          (Number(p.ndvi) || 0) >= 0.3 ? 'stressed' : 'unhealthy'
                        }`}>
                          {(Number(p.ndvi) || 0) >= 0.85 ? 'Optimal' :
                           (Number(p.ndvi) || 0) >= 0.7 ? 'Healthy' :
                           (Number(p.ndvi) || 0) >= 0.5 ? 'Moderate' :
                           (Number(p.ndvi) || 0) >= 0.3 ? 'Stressed' : 'Unhealthy'}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>

      {tab === 'legend' && (
        <div className="bi-modal">
          <div className="bi-modal-content">
            <div className="bi-modal-header">
              <h3>NDVI Health Scale Legend</h3>
              <button className="bi-modal-close" onClick={() => setTab(null)}>×</button>
            </div>
            <div className="bi-modal-body">
              <div className="bi-legend-grid">
                {['Unhealthy', 'Stressed', 'Moderate', 'Healthy', 'Optimal'].map((label, idx) => (
                  <div key={label} className="bi-legend-item">
                    <div className="bi-legend-color" style={{ background: ['#d94e3f', '#f2a261', '#e9c46a', '#8ab17d', '#2a9d8f'][idx] }}></div>
                    <div className="bi-legend-info">
                      <div className="bi-legend-label">{label}</div>
                      <div className="bi-legend-range">
                        {idx === 0 && '< 0.3'}
                        {idx === 1 && '0.3 - 0.5'}
                        {idx === 2 && '0.5 - 0.7'}
                        {idx === 3 && '0.7 - 0.85'}
                        {idx === 4 && '> 0.85'}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {tab === 'filters' && (
        <div className="bi-modal">
          <div className="bi-modal-content">
            <div className="bi-modal-header">
              <h3>Data Filters</h3>
              <button className="bi-modal-close" onClick={() => setTab(null)}>×</button>
            </div>
            <div className="bi-modal-body">
              <div className="bi-filter-group">
                <label>NDVI Range</label>
                <div className="bi-filter-range">
                  <input type="number" placeholder="Min" step="0.1" min="0" max="1" />
                  <span>to</span>
                  <input type="number" placeholder="Max" step="0.1" min="0" max="1" />
                </div>
              </div>
              <div className="bi-filter-group">
                <label>Health Status</label>
                <div className="bi-filter-checkboxes">
                  {['Unhealthy', 'Stressed', 'Moderate', 'Healthy', 'Optimal'].map(status => (
                    <label key={status} className="bi-checkbox">
                      <input type="checkbox" defaultChecked />
                      <span>{status}</span>
                    </label>
                  ))}
                </div>
              </div>
              <div className="bi-filter-actions">
                <button className="bi-btn bi-btn-primary">Apply Filters</button>
                <button className="bi-btn bi-btn-secondary">Reset</button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

export default Dashboard
