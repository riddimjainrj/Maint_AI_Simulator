import { useCallback, useEffect, useState } from 'react'
import { fetchMaintenanceReports, fetchTelemetryReadings, type MaintenanceReport, type TelemetryReading } from '../api/client'

const SENSORS = [
  { key: 'axial', label: 'Axial', unit: 'mm/s' },
  { key: 'vertical', label: 'Vertical', unit: 'mm/s' },
  { key: 'horizontal', label: 'Horizontal', unit: 'mm/s' },
  { key: 'temperature', label: 'Temperature', unit: '°C' },
] as const

function format(value: number | undefined, unit: string) {
  return value === undefined ? '—' : `${value.toFixed(2)} ${unit}`
}

export default function TelemetryPage() {
  const [readings, setReadings] = useState<TelemetryReading[]>([])
  const [totalReadings, setTotalReadings] = useState(0)
  const [reports, setReports] = useState<MaintenanceReport[]>([])
  const [error, setError] = useState<string | null>(null)
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null)

  const refresh = useCallback(async (signal?: AbortSignal) => {
    try {
      const latest = await fetchTelemetryReadings(100, undefined, signal)
      const recentReports = await fetchMaintenanceReports(10, signal)
      setReadings(latest.readings)
      setTotalReadings(latest.totalCount)
      setReports(recentReports)
      setLastUpdated(new Date())
      setError(null)
    } catch (reason) {
      if (signal?.aborted) return
      setError(reason instanceof Error ? reason.message : 'Could not read telemetry')
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    void refresh(controller.signal)
    const timer = window.setInterval(() => void refresh(controller.signal), 2500)
    return () => {
      controller.abort()
      window.clearInterval(timer)
    }
  }, [refresh])

  const abnormalCount = readings.filter((reading) => reading.abnormal).length
  const status = error ? 'Backend unavailable' : readings.length ? 'Receiving data' : 'Waiting for data'

  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold text-slate-900">Live equipment readings</h2>
          <p className="mt-1 text-sm text-slate-600">
            Telemetry received by MaintAI, refreshed every 2.5 seconds.
          </p>
        </div>
        <div className="flex items-center gap-2 text-sm">
          <span className={`h-2.5 w-2.5 rounded-full ${error ? 'bg-red-500' : readings.length ? 'bg-emerald-500' : 'bg-amber-400'}`} />
          <span className="font-medium text-slate-700">{status}</span>
          {lastUpdated && <span className="text-slate-500">· Updated {lastUpdated.toLocaleTimeString()}</span>}
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <Stat label="Total readings stored" value={totalReadings.toLocaleString()} />
        <Stat label="Threshold alerts shown" value={abnormalCount.toLocaleString()} tone="amber" />
        <Stat label="Equipment" value={new Set(readings.map((reading) => reading.asset_id)).size.toString()} />
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          {error}. Start the backend and apply migrations, then retry.
        </div>
      )}

      {reports.length > 0 && <div className="space-y-3">
        <h3 className="text-lg font-semibold text-slate-900">Maintenance reports</h3>
        {reports.map((report) => <article key={report.id} className={`rounded-xl border p-4 shadow-sm ${report.status === 'active' ? 'border-amber-200 bg-amber-50' : 'border-slate-200 bg-white'}`}>
          <div className="flex flex-wrap items-center justify-between gap-2"><h4 className="font-semibold text-slate-900">{report.status === 'active' ? 'Active review report' : 'Cleared report'} · {report.asset_name}</h4><span className="text-xs text-slate-500">{new Date(report.created_at).toLocaleString()} · {report.id.slice(0, 8)}</span></div>
          <p className="mt-2 text-sm text-slate-700">{report.summary}</p>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-700">{report.recommended_checks.map((check) => <li key={check}>{check}</li>)}</ul>
          <p className="mt-2 text-xs text-amber-800">Rule-based prototype draft for qualified human review; not an OEM diagnosis or work authorization.</p>
        </article>)}
      </div>}

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
          <h3 className="font-semibold text-slate-900">Recent stream</h3>
          <span className="text-xs text-slate-500">Newest first · simulated and field sources</span>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-[1050px] w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Reading time</th>
                <th className="px-4 py-3">Equipment / point</th>
                {SENSORS.map((sensor) => <th key={sensor.key} className="px-4 py-3">{sensor.label}</th>)}
                <th className="px-4 py-3">Source</th>
                <th className="px-4 py-3">Condition</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {readings.map((reading) => (
                <tr key={reading.id} className={reading.abnormal ? 'bg-amber-50/60' : ''}>
                  <td className="whitespace-nowrap px-4 py-3 text-slate-600">
                    {new Date(reading.timestamp).toLocaleString()}
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-medium text-slate-900">{reading.asset_name}</div>
                    <div className="text-xs text-slate-500">{reading.location}</div>
                  </td>
                  {SENSORS.map((sensor) => (
                    <td key={sensor.key} className="whitespace-nowrap px-4 py-3 tabular-nums text-slate-700">
                      {format(reading.parameters[sensor.key], reading.units[sensor.key] ?? sensor.unit)}
                    </td>
                  ))}
                  <td className="px-4 py-3 capitalize text-slate-600">{reading.source}</td>
                  <td className="px-4 py-3">
                    {reading.abnormal ? (
                      <span className="rounded-full bg-amber-100 px-2.5 py-1 text-xs font-semibold text-amber-800">
                        {reading.threshold_hits.map((hit) => hit.parameter).join(', ')} high
                      </span>
                    ) : (
                      <span className="rounded-full bg-emerald-100 px-2.5 py-1 text-xs font-semibold text-emerald-800">Normal</span>
                    )}
                  </td>
                </tr>
              ))}
              {!readings.length && (
                <tr><td colSpan={8} className="px-4 py-12 text-center text-slate-500">No telemetry received yet. Start the simulator or connect the AssetCare bridge.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
      <p className="text-xs text-slate-500">
        Rotating-equipment readings use configured threshold markers. The AI4I classifier and forecast reports apply only to the matching generic process profile.
      </p>
    </section>
  )
}

function Stat({ label, value, tone = 'slate' }: { label: string; value: string; tone?: 'slate' | 'amber' }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <p className="text-sm text-slate-500">{label}</p>
      <p className={`mt-1 text-2xl font-semibold ${tone === 'amber' ? 'text-amber-700' : 'text-slate-900'}`}>{value}</p>
    </div>
  )
}
