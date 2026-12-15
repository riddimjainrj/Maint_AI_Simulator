import { useEffect, useRef, useState } from 'react'
import { fetchMaintenanceReports, fetchTelemetryReadings, subscribeTelemetryReadings, type MaintenanceReport, type TelemetryConnectionState, type TelemetryReading } from '../api/client'
import HealthStatus from '../components/HealthStatus'
import './DashboardPage.css'

const SIMULATOR_URL = import.meta.env.VITE_SIMULATOR_HOST
  ? `https://${import.meta.env.VITE_SIMULATOR_HOST}`
  : `${window.location.protocol}//${window.location.hostname}:${import.meta.env.VITE_SIMULATOR_PORT || '8091'}`

type PageRoute = 'overview' | 'telemetry' | 'eda' | 'assistant'
type SensorKey = 'axial' | 'vertical' | 'horizontal' | 'temperature' | 'air_temperature_k' | 'process_temperature_k' | 'rotational_speed_rpm' | 'torque_nm' | 'tool_wear_min'
const HISTORY_POINTS = 36
const FORECAST_STEPS = 6
const ASSETS = [
  { id: 'C1-PROCESS-CT-FAN-3-GEARBOX', label: 'C1 Process CT Fan-3 · Gearbox' },
  { id: 'P201-COOLING-WATER-PUMP', label: 'Cooling Water Pump P-201' },
  { id: 'AI4I-PROCESS-001', label: 'AI4I Generic Process Machine M-01' },
]
const SIGNALS: Record<SensorKey, { label: string; unit: string; marker: number; direction?: 'lte' | 'gte' }> = {
  axial: { label: 'Axial vibration', unit: 'mm/s', marker: 7 },
  vertical: { label: 'Vertical vibration', unit: 'mm/s', marker: 7 },
  horizontal: { label: 'Horizontal vibration', unit: 'mm/s', marker: 7 },
  temperature: { label: 'Temperature', unit: '°C', marker: 80 },
  air_temperature_k: { label: 'Air temperature', unit: 'K', marker: 303 },
  process_temperature_k: { label: 'Process temperature', unit: 'K', marker: 314 },
  rotational_speed_rpm: { label: 'Rotational speed', unit: 'rpm', marker: 1380, direction: 'lte' },
  torque_nm: { label: 'Torque', unit: 'Nm', marker: 65 },
  tool_wear_min: { label: 'Tool wear', unit: 'min', marker: 200 },
}
const AI4I_ASSET = 'AI4I-PROCESS-001'
const AI4I_SIGNALS: SensorKey[] = ['air_temperature_k', 'process_temperature_k', 'rotational_speed_rpm', 'torque_nm', 'tool_wear_min']
const ROTATING_SIGNALS: SensorKey[] = ['axial', 'vertical', 'horizontal', 'temperature']

function mergeReadings(...groups: TelemetryReading[][]): TelemetryReading[] {
  const unique = new Map<string, TelemetryReading>()
  groups.flat().forEach((reading) => unique.set(reading.id, reading))
  return [...unique.values()].sort((a, b) => Date.parse(b.timestamp) - Date.parse(a.timestamp)).slice(0, 300)
}

function forecastLinear(values: number[], steps: number): number[] {
  if (values.length < 8) return []
  const sample = values.slice(-24)
  const meanX = (sample.length - 1) / 2
  const meanY = sample.reduce((sum, value) => sum + value, 0) / sample.length
  const numerator = sample.reduce((sum, value, index) => sum + (index - meanX) * (value - meanY), 0)
  const denominator = sample.reduce((sum, _value, index) => sum + (index - meanX) ** 2, 0)
  const slope = denominator ? numerator / denominator : 0
  return Array.from({ length: steps }, (_, index) => meanY + slope * (sample.length + index - meanX))
}

function findOutliers(values: number[]): number[] {
  const anomalies: number[] = []
  for (let index = 6; index < values.length; index += 1) {
    const baseline = values.slice(Math.max(0, index - 12), index).sort((a, b) => a - b)
    const middle = Math.floor(baseline.length / 2)
    const median = baseline.length % 2 ? baseline[middle] : (baseline[middle - 1] + baseline[middle]) / 2
    const deviations = baseline.map((value) => Math.abs(value - median)).sort((a, b) => a - b)
    const madMiddle = Math.floor(deviations.length / 2)
    const mad = deviations.length % 2 ? deviations[madMiddle] : (deviations[madMiddle - 1] + deviations[madMiddle]) / 2
    const scale = Math.max(mad * 1.4826, Math.abs(median) * 0.03, 0.1)
    if (Math.abs(values[index] - median) > 3.5 * scale) anomalies.push(index)
  }
  return anomalies
}

function MiniTrend({ readings, assetId, location, sensor }: { readings: TelemetryReading[]; assetId: string; location: string; sensor: SensorKey }) {
  const config = SIGNALS[sensor]
  const rows = readings.filter((reading) => reading.asset_id === assetId && reading.location === location && typeof reading.parameters[sensor] === 'number').slice(0, HISTORY_POINTS).reverse()
  const values = rows.map((row) => row.parameters[sensor])
  const forecast = forecastLinear(values, FORECAST_STEPS)
  const outliers = findOutliers(values)
  const max = Math.max(config.marker * 1.25, ...values, ...forecast) || 1
  const y = (value: number) => 104 - (value / max) * 78
  const totalPoints = values.length + forecast.length
  const x = (index: number) => totalPoints > 1 ? 18 + index * (264 / (totalPoints - 1)) : 150
  const points = values.map((value, index) => `${x(index)},${y(value)}`).join(' ')
  const forecastPoints = forecast.map((value, index) => `${x(values.length - 1 + index)},${y(value)}`).join(' ')
  const firstX = values.length > 1 ? x(0) : 150
  const lastX = values.length > 1 ? x(values.length - 1) : 150
  const last = values.at(-1)
  const forecastEnd = forecast.at(-1)
  const forecastCrossing = forecast.some((value) => config.direction === 'lte' ? value <= config.marker : value >= config.marker)
  return <div className="trend-wrap">
    <div className="trend-heading"><div><span className="trend-kicker">LIVE · {config.label.toUpperCase()}</span><strong>{last === undefined ? '—' : `${last.toFixed(2)} ${config.unit}`}</strong></div><div className="forecast-heading"><span className="trend-window">{forecast.length ? `FORECAST +${forecast.length} SAMPLES` : 'FORECAST NEEDS 8 SAMPLES'}</span><strong>{forecastEnd === undefined ? '—' : `${forecastEnd.toFixed(2)} ${config.unit}`}</strong></div></div>
    <svg viewBox="0 0 300 124" className="trend-chart" role="img" aria-label={`${config.label} live trend, forecast, and anomaly markers for ${location}`}>
      <defs><linearGradient id={`trendFill-${sensor}`} x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stopColor="#31aa7d" stopOpacity=".27" /><stop offset="100%" stopColor="#31aa7d" stopOpacity="0" /></linearGradient></defs>
      {[26, 64, 102].map((y) => <line key={y} x1="18" x2="282" y1={y} y2={y} stroke="#e6ede8" strokeDasharray="3 5" />)}
      <line x1="18" x2="282" y1={y(config.marker)} y2={y(config.marker)} stroke="#efa15f" strokeDasharray="5 5" />
      {values.length > 0 && <><polygon points={`${firstX},110 ${points} ${lastX},110`} fill={`url(#trendFill-${sensor})`} /><polyline points={points} fill="none" stroke="#188967" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />{values.length === 1 && <circle cx="150" cy={y(values[0])} r="4" fill="#188967" />}</>}
      {forecast.length > 0 && <><line x1={x(values.length - 1)} x2={x(values.length - 1)} y1="20" y2="110" stroke="#bbc7c0" strokeDasharray="3 4" /><polyline points={`${x(values.length - 1)},${y(values.at(-1) ?? 0)} ${forecastPoints}`} fill="none" stroke={forecastCrossing ? '#d65f50' : '#4277b7'} strokeWidth="2.5" strokeDasharray="5 4" strokeLinecap="round" strokeLinejoin="round" />{forecast.map((value, index) => (config.direction === 'lte' ? value <= config.marker : value >= config.marker) && <circle key={`forecast-hit-${index}`} cx={x(values.length + index)} cy={y(value)} r="4" fill="#d65f50" stroke="white" strokeWidth="1.5" />)}</>}
      {outliers.map((index) => <circle key={`outlier-${index}`} cx={x(index)} cy={y(values[index])} r="4" fill="#d65f50" stroke="white" strokeWidth="1.5"><title>Statistical anomaly: {values[index].toFixed(2)} {config.unit}</title></circle>)}
      <text x="282" y={Math.max(12, y(config.marker) - 4)} textAnchor="end" fill="#b76a28" fontSize="8">MARKER {config.direction === 'lte' ? '≤' : '≥'} {config.marker}</text>
    </svg>
    <div className="trend-axis"><span>Earlier</span><span>Now</span><span>+{FORECAST_STEPS}</span></div>
    <div className="forecast-legend"><span><i className="legend-live" />Observed</span><span><i className="legend-forecast" />Linear forecast</span><span><i className="legend-anomaly" />Anomaly / marker crossing</span></div>
    <p className={`forecast-note ${forecastCrossing ? 'forecast-note-alert' : ''}`}>{forecast.length === 0 ? 'Collect at least 8 readings to show a trend forecast.' : forecastCrossing ? `Forecast crosses the configured ${config.marker} ${config.unit} review marker within the next ${forecast.length} samples.` : `${outliers.length} statistical outlier${outliers.length === 1 ? '' : 's'} flagged · no forecast marker crossing in the next ${forecast.length} samples.`}</p>
  </div>
}

export default function DashboardPage({ onNavigate }: { onNavigate: (page: PageRoute) => void }) {
  const [readings, setReadings] = useState<TelemetryReading[]>([])
  const [totalCount, setTotalCount] = useState(0)
  const [reports, setReports] = useState<MaintenanceReport[]>([])
  const [loadError, setLoadError] = useState(false)
  const [connection, setConnection] = useState<TelemetryConnectionState>('connecting')
  const [selectedAsset, setSelectedAsset] = useState(ASSETS[0].id)
  const [selectedSignal, setSelectedSignal] = useState<SensorKey>('horizontal')
  const [selectedLocation, setSelectedLocation] = useState('')
  const seenIds = useRef(new Set<string>())
  useEffect(() => {
    const controller = new AbortController()
    const refresh = async () => {
      try {
        const [telemetry, reportRows] = await Promise.all([fetchTelemetryReadings(100, undefined, controller.signal), fetchMaintenanceReports(8, controller.signal)])
        telemetry.readings.forEach((reading) => seenIds.current.add(reading.id))
        setReadings((current) => mergeReadings(telemetry.readings, current))
        setTotalCount(telemetry.totalCount)
        setReports(reportRows)
        setLoadError(false)
      } catch (error) {
        if (!controller.signal.aborted) setLoadError(true)
      }
    }
    void refresh()
    const stopStream = subscribeTelemetryReadings((reading) => {
      if (seenIds.current.has(reading.id)) return
      seenIds.current.add(reading.id)
      if (seenIds.current.size > 1000) seenIds.current.delete(seenIds.current.values().next().value!)
      setReadings((current) => mergeReadings([reading], current))
    }, (state) => {
      setConnection(state)
      if (state === 'connected') setLoadError(false)
    })
    const refreshTimer = window.setInterval(() => void refresh(), 5000)
    return () => { controller.abort(); stopStream(); window.clearInterval(refreshTimer) }
  }, [])

  const latest = readings[0]
  const locations = [...new Set(readings.filter((reading) => reading.asset_id === selectedAsset).map((reading) => reading.location))]
  const effectiveLocation = locations.includes(selectedLocation) ? selectedLocation : locations[0] ?? ''
  const chartLocation = effectiveLocation
  const chartLatest = readings.find((reading) => reading.asset_id === selectedAsset && reading.location === chartLocation)
  const activeReports = reports.filter((report) => report.status === 'active')
  const currentAlert = activeReports[0]
  const availableSignals = selectedAsset === AI4I_ASSET ? AI4I_SIGNALS : ROTATING_SIGNALS
  const effectiveSignal = availableSignals.includes(selectedSignal) ? selectedSignal : availableSignals[0]
  return <section className="overview-grid">
    <div className="overview-main">
      <div className="equipment-hero">
        <div className="hero-noise" />
        <div className="hero-top"><span className="hero-eyebrow"><i /> MONITORED ASSET</span><span className="asset-code">ASSET · GBX-001</span></div>
        <div className="hero-bottom"><div><p className="hero-site">COREX-1&2 <span> / </span> PROCESS AIR SYSTEM</p><h2>C1 Process CT Fan-3</h2><p className="hero-equipment">Gearbox · Input DE / Output DE</p></div><div className={`condition-stamp ${currentAlert ? 'condition-alert' : ''}`}><span className="condition-ring">{currentAlert ? '!' : '✓'}</span><span>{currentAlert ? 'REVIEW' : latest ? 'NORMAL' : 'STANDBY'}<small>{currentAlert ? 'Active anomaly' : latest ? 'Within markers' : 'Awaiting stream'}</small></span></div></div>
        <div className="hero-accent" />
      </div>

      <div className="metric-grid">
        <Metric label="Readings stored" value={totalCount.toLocaleString()} note="all-time in telemetry" icon="01" />
        <Metric label="Active report" value={activeReports.length.toString().padStart(2, '0')} note={currentAlert ? 'needs human review' : 'no open anomaly'} tone={currentAlert ? 'amber' : 'green'} icon="02" />
        <Metric label="Latest signal" value={latest ? new Date(latest.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '—'} note={loadError ? 'backend unavailable' : 'stream timestamp'} icon="03" />
      </div>

      <div className="overview-card trend-card">
        <div className="section-title-row"><div><p className="section-overline">SIGNAL HEALTH</p><h3>Live sensor trend</h3></div><div className={`chart-connection connection-${connection}`}><i />{connection === 'connected' ? 'LIVE' : connection === 'reconnecting' ? 'RECONNECTING' : connection === 'closed' ? 'OFFLINE' : 'CONNECTING'}</div></div>
        <div className="chart-controls">
          <label>Equipment<select value={selectedAsset} onChange={(event) => { setSelectedAsset(event.target.value); setSelectedLocation('') }}>{ASSETS.map((asset) => <option key={asset.id} value={asset.id}>{asset.label}</option>)}</select></label>
          <label>Measurement point<select value={chartLocation} onChange={(event) => setSelectedLocation(event.target.value)}>{locations.length ? locations.map((location) => <option key={location} value={location}>{location}</option>) : <option value="">Waiting for readings</option>}</select></label>
          <label>Parameter<select value={effectiveSignal} onChange={(event) => setSelectedSignal(event.target.value as SensorKey)}>{availableSignals.map((key) => <option key={key} value={key}>{SIGNALS[key].label}</option>)}</select></label>
        </div>
        {chartLocation ? <MiniTrend readings={readings} assetId={selectedAsset} location={chartLocation} sensor={effectiveSignal} /> : <p className="empty-hint">Start a simulator stream to draw live values here.</p>}
        {chartLatest && <p className="chart-stamp">Last sample · {new Date(chartLatest.timestamp).toLocaleTimeString()} · {chartLatest.source}</p>}
        <button type="button" className="text-link chart-view-link" onClick={() => onNavigate('telemetry')}>View readings <span>↗</span></button>
      </div>

      {currentAlert ? <div className="priority-card"><div className="priority-marker">!</div><div className="priority-copy"><p className="section-overline">PRIORITY REVIEW · {currentAlert.status.toUpperCase()}</p><h3>{currentAlert.asset_name}</h3><p>{currentAlert.summary}</p></div><button type="button" onClick={() => onNavigate('telemetry')}>Open report <span>→</span></button></div> : <div className="quiet-card"><span className="quiet-check">✓</span><div><strong>No active anomaly report</strong><p>When a sensor crosses its configured marker, MaintAI opens a review draft here.</p></div></div>}
    </div>

    <aside className="overview-rail">
      <div className="overview-card readings-card"><div className="section-title-row"><div><p className="section-overline">LATEST SNAPSHOT</p><h3>Sensor readings</h3></div><span className={`live-beacon ${latest ? 'beacon-live' : ''}`} title={latest ? 'Readings received' : 'Waiting for readings'} /></div>
        {latest ? <div className="sensor-list">{Object.entries(latest.parameters).filter(([key]) => key in SIGNALS).map(([key, value]) => { const signal = SIGNALS[key as SensorKey]; const high = signal.direction === 'lte' ? value <= signal.marker : value >= signal.marker; return <div key={key} className="sensor-line"><span>{signal.label}</span><strong className={high ? 'sensor-high' : ''}>{value.toFixed(2)} <small>{latest.units[key] ?? signal.unit}</small></strong></div> })}</div> : <div className="rail-empty"><span>◌</span><p>No readings yet</p><small>Start your first simulation stream.</small></div>}
        <button type="button" className="rail-button" onClick={() => onNavigate('telemetry')}>Open live readings <span>→</span></button>
      </div>

      <div className="overview-card quick-card"><p className="section-overline">QUICK ACCESS</p><h3>Ready when you are</h3><button type="button" onClick={() => window.open(SIMULATOR_URL, '_blank', 'noopener,noreferrer')}><span className="quick-icon mint">⌁</span><span><strong>Run a simulation</strong><small>Stream synthetic sensor values</small></span><b>→</b></button><button type="button" onClick={() => onNavigate('assistant')}><span className="quick-icon violet">✳</span><span><strong>Ask the RAG assistant</strong><small>Use readings + gearbox guidance</small></span><b>→</b></button><button type="button" onClick={() => onNavigate('eda')}><span className="quick-icon sand">▤</span><span><strong>Explore failure data</strong><small>Review dataset and patterns</small></span><b>→</b></button></div>

      <div className="system-card"><div className="system-card-head"><span className="system-orb">◈</span><span><strong>Platform status</strong><small>API connection</small></span></div><HealthStatus /></div>
      <p className="data-note">Signals are simulated for this prototype. Thresholds are configurable markers, not certified OEM limits.</p>
    </aside>
  </section>
}

function Metric({ label, value, note, icon, tone = 'default' }: { label: string; value: string; note: string; icon: string; tone?: 'default' | 'amber' | 'green' }) {
  return <article className="metric-card"><div className="metric-top"><span>{label}</span><small>{icon}</small></div><strong className={`metric-value tone-${tone}`}>{value}</strong><p>{note}</p></article>
}
