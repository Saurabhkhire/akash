import React, { useState, useEffect, useCallback } from 'react'
import { Shield, AlertTriangle, MapPin, Plus, RefreshCw } from 'lucide-react'
import './App.css'

// Use /api in dev (Vite proxy rewrites to backend). In prod, use '' for same-origin.
const API = (import.meta.env.VITE_API_URL ?? (import.meta.env.DEV ? '/api' : '')).replace(/\/$/, '')

function App() {
  const [threats, setThreats] = useState([])
  const [dangerZones, setDangerZones] = useState([])
  const [loading, setLoading] = useState(true)
  const [tickets, setTickets] = useState([])
  const [showForm, setShowForm] = useState(true)
  const [form, setForm] = useState({
    description: '',
    threat_percent: 50,
    risk: 'medium',
    place: '',
    contact_name: '',
    contact_email: '',
    contact_phone: '',
    building: '',
    send_email: true,
    send_sms: true,
  })
  const [submitting, setSubmitting] = useState(false)
  const [filter, setFilter] = useState('all')

  const fetchData = useCallback(async () => {
    try {
      const [tRes, dRes, ticketRes] = await Promise.all([
        fetch(`${API}/threats?limit=100`),
        fetch(`${API}/danger-zones`),
        fetch(`${API}/emergency-tickets`),
      ])
      if (tRes.ok) setThreats(await tRes.json())
      if (dRes.ok) setDangerZones(await dRes.json())
      if (ticketRes.ok) setTickets(await ticketRes.json())
      else if (ticketRes.status === 404) setTickets([])
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchData()
    const id = setInterval(fetchData, 30000)
    return () => clearInterval(id)
  }, [fetchData])

  const handleSubmit = async (e) => {
    e.preventDefault()
    setSubmitting(true)
    try {
      const res = await fetch(`${API}/threats`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(form),
      })
      if (res.ok) {
        setForm({ ...form, description: '', place: '', contact_name: '', contact_email: '', contact_phone: '', building: '' })
        fetchData()
      } else {
        const err = await res.json()
        alert(err.detail || 'Failed to report threat')
      }
    } catch (e) {
      alert('Network error: ' + e.message)
    } finally {
      setSubmitting(false)
    }
  }

  const filtered = filter === 'all' ? threats : threats.filter((t) => t.status === filter)
  const ongoing = threats.filter((t) => t.status === 'open')

  return (
    <div className="app">
      <header>
        <Shield className="logo" />
        <h1>Threat Detection System</h1>
        <p>AI-powered security • AkashML • Autonomous agent</p>
      </header>

      <section className="stats">
        <div className="stat">
          <span className="n">{threats.length}</span>
          <span>Total Cases</span>
        </div>
        <div className="stat warn">
          <span className="n">{ongoing.length}</span>
          <span>Ongoing</span>
        </div>
        <div className="stat danger">
          <span className="n">{dangerZones.length}</span>
          <span>Danger Zones</span>
        </div>
      </section>

      <div className="main-layout">
        <div className="pane pane-left">
          <section className="danger-zones">
            <h2><MapPin size={20} /> Danger Zones</h2>
            {loading ? <p>Loading...</p> : dangerZones.length === 0 ? <p className="muted">No dangerous areas yet</p> : (
              <ul>
                {dangerZones.map((z, i) => (
                  <li key={i}><AlertTriangle size={16} /> {z.place}</li>
                ))}
              </ul>
            )}
          </section>

          <section className="tickets">
            <div className="header">
              <h2>Emergency Tickets</h2>
            </div>
            {loading ? <p>Loading...</p> : tickets.length === 0 ? (
              <p className="muted">No emergency tickets yet</p>
            ) : (
              <div className="table-wrap small">
                <table>
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Severity</th>
                      <th>Summary</th>
                      <th>Units</th>
                      <th>Time</th>
                    </tr>
                  </thead>
                  <tbody>
                    {tickets.map((t) => (
                      <tr key={t.id}>
                        <td>{t.id}</td>
                        <td><span className={`badge ${t.severity}`}>{t.severity}</span></td>
                        <td title={t.summary}>{(t.summary || '').slice(0, 60)}...</td>
                        <td>{(t.dispatched_units || []).join(', ') || '-'}</td>
                        <td>{new Date(t.created_at).toLocaleTimeString()}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="cases">
            <div className="header">
              <h2>Case History</h2>
              <select value={filter} onChange={(e) => setFilter(e.target.value)}>
                <option value="all">All</option>
                <option value="open">Open</option>
                <option value="acknowledged">Acknowledged</option>
                <option value="resolved">Resolved</option>
              </select>
              <button className="icon" onClick={fetchData}><RefreshCw size={18} /></button>
            </div>
            {loading ? <p>Loading...</p> : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Description</th>
                      <th>Place</th>
                      <th>Risk</th>
                      <th>%</th>
                      <th>Status</th>
                      <th>Danger Zone</th>
                      <th>Alerts</th>
                      <th>Time</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filtered.map((t) => (
                      <tr key={t.id} className={t.status}>
                        <td>{t.id}</td>
                        <td title={t.description}>{t.description.slice(0, 40)}...</td>
                        <td>{t.place}</td>
                        <td><span className={`badge ${t.risk}`}>{t.risk}</span></td>
                        <td>{t.threat_percent}%</td>
                        <td><span className="status">{t.status}</span></td>
                        <td>{t.is_danger_zone ? <AlertTriangle color="var(--danger)" /> : '-'}</td>
                        <td>{[t.email_sent && 'E', t.sms_sent && 'S', t.emergency_notified && '911'].filter(Boolean).join(' ') || '-'}</td>
                        <td>{new Date(t.created_at).toLocaleString()}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>

        <div className={`pane pane-right ${showForm ? 'open' : 'collapsed'}`}>
          <div className="pane-toggle" onClick={() => setShowForm((v) => !v)}>
            <Plus size={16} /> {showForm ? 'Hide manual input' : 'Show manual input'}
          </div>

          {showForm && (
            <section className="report">
              <h2><Plus size={20} /> Report New Threat</h2>
              <p className="muted small">
                Automatic feeds can push threats every minute. This form is for manual overrides or new incidents.
                Recent duplicate threats within 60s will not resend email/SMS.
              </p>
              <form onSubmit={handleSubmit}>
                <div className="row">
                  <label>Description *</label>
                  <input
                    value={form.description}
                    onChange={(e) => setForm({ ...form, description: e.target.value })}
                    placeholder="e.g. person is choking someone"
                    required
                  />
                </div>
                <div className="row cols">
                  <div>
                    <label>Threat %</label>
                    <input type="number" min={0} max={100} value={form.threat_percent} onChange={(e) => setForm({ ...form, threat_percent: +e.target.value })} />
                  </div>
                  <div>
                    <label>Risk</label>
                    <select value={form.risk} onChange={(e) => setForm({ ...form, risk: e.target.value })}>
                      <option value="low">Low</option>
                      <option value="medium">Medium</option>
                      <option value="high">High</option>
                    </select>
                  </div>
                </div>
                <div className="row cols">
                  <div>
                    <label>Place *</label>
                    <input value={form.place} onChange={(e) => setForm({ ...form, place: e.target.value })} placeholder="Room 411, Common Area" required />
                  </div>
                  <div>
                    <label>Building</label>
                    <input value={form.building} onChange={(e) => setForm({ ...form, building: e.target.value })} placeholder="Building A" />
                  </div>
                </div>
                <div className="row cols">
                  <div>
                    <label>Contact Name *</label>
                    <input value={form.contact_name} onChange={(e) => setForm({ ...form, contact_name: e.target.value })} required />
                  </div>
                  <div>
                    <label>Contact Email *</label>
                    <input type="email" value={form.contact_email} onChange={(e) => setForm({ ...form, contact_email: e.target.value })} required />
                  </div>
                  <div>
                    <label>Contact Phone</label>
                    <input value={form.contact_phone} onChange={(e) => setForm({ ...form, contact_phone: e.target.value })} placeholder="+1234567890" />
                  </div>
                </div>
                <div className="row check">
                  <label><input type="checkbox" checked={form.send_email} onChange={(e) => setForm({ ...form, send_email: e.target.checked })} /> Send Email</label>
                  <label><input type="checkbox" checked={form.send_sms} onChange={(e) => setForm({ ...form, send_sms: e.target.checked })} /> Send SMS</label>
                </div>
                <button type="submit" disabled={submitting}>{submitting ? 'Reporting...' : 'Report Threat'}</button>
              </form>
            </section>
          )}
        </div>
      </div>

      <footer>
        <p>Deployed on Akash Network • Powered by AkashML</p>
      </footer>
    </div>
  )
}

export default App
