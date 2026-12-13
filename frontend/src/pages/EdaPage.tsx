import { useEffect, useState } from 'react'
import {
  ApiError,
  fetchDatasets,
  fetchEda,
  uploadDataset,
  type DatasetInfo,
  type EdaBundle,
  type QualityReport,
  fetchTelemetryReadings,
  type TelemetryReading,
} from '../api/client'
import { COLORS } from '../components/chartColors'
import { BoxPlots, ClassHistogram, CorrelationHeatmap, HorizontalBars, Legend } from '../components/charts'

const LABELS: Record<string, string> = {
  air_temperature_k: 'Air temperature',
  process_temperature_k: 'Process temperature',
  rotational_speed_rpm: 'Rotational speed',
  torque_nm: 'Torque',
  tool_wear_min: 'Tool wear',
  machine_failure: 'Machine failure',
  twf: 'TWF',
  hdf: 'HDF',
  pwf: 'PWF',
  osf: 'OSF',
  rnf: 'RNF',
}

const pct = (v: number, digits = 2) => `${(100 * v).toFixed(digits)}%`

function Card({ title, subtitle, children }: { title: string; subtitle?: string; children: React.ReactNode }) {
  return (
    <section className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
      <h2 className="text-base font-semibold text-slate-900">{title}</h2>
      {subtitle && <p className="mt-0.5 text-sm text-slate-500">{subtitle}</p>}
      <div className="mt-4">{children}</div>
    </section>
  )
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-slate-200 px-4 py-3">
      <div className="text-xs text-slate-500">{label}</div>
      <div className="mt-1 text-xl font-semibold tabular-nums text-slate-900">{value}</div>
    </div>
  )
}

function LiveSimulatorAnalysis() {
  const [readings, setReadings] = useState<TelemetryReading[]>([])
  const [storedCount, setStoredCount] = useState(0)
  const [assetId, setAssetId] = useState('all')
  const [error, setError] = useState<string | null>(null)
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null)

  useEffect(() => {
    let active = true
    const refresh = async () => {
      try {
        const result = await fetchTelemetryReadings(500)
        if (!active) return
        setReadings(result.readings.filter((reading) => reading.source === 'simulation'))
        setStoredCount(result.totalCount)
        setUpdatedAt(new Date())
        setError(null)
      } catch (reason) {
        if (active) setError(reason instanceof Error ? reason.message : 'Could not load simulator telemetry')
      }
    }
    void refresh()
    const timer = window.setInterval(() => void refresh(), 3000)
    return () => {
      active = false
      window.clearInterval(timer)
    }
  }, [])

  const assets = Array.from(new Map(readings.map((reading) => [reading.asset_id, reading.asset_name])).entries())
  const selected = assetId === 'all' ? readings : readings.filter((reading) => reading.asset_id === assetId)
  const chronological = [...selected].reverse()
  const parameters = Array.from(new Set(selected.flatMap((reading) => Object.keys(reading.parameters))))
  const abnormalCount = selected.filter((reading) => reading.abnormal).length
  const recent = selected.slice(0, 20)

  return (
    <Card title="Live simulator data analysis" subtitle="Saved telemetry from the simulator, refreshed every 3 seconds. Historical readings remain in PostgreSQL; charts show the latest 500 stored readings.">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-sm">
          <span className="h-2.5 w-2.5 rounded-full bg-emerald-500" />
          <span className="font-medium text-slate-800">Reading stored by MaintAI</span>
          {updatedAt && <span className="text-slate-500">· refreshed {updatedAt.toLocaleTimeString()}</span>}
        </div>
        <label className="text-sm text-slate-600">Equipment{' '}
          <select value={assetId} onChange={(event) => setAssetId(event.target.value)} className="rounded-md border border-slate-300 bg-white px-2 py-1">
            <option value="all">All simulated equipment</option>
            {assets.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
          </select>
        </label>
      </div>
      {error && <p className="mt-3 rounded-md bg-red-50 p-3 text-sm text-red-700">Telemetry refresh failed: {error}</p>}
      {selected.length === 0 ? <p className="mt-4 rounded-md bg-slate-50 p-5 text-sm text-slate-600">No simulator readings are stored yet. Start an equipment simulator; incoming readings will appear here automatically.</p> : <>
        <div className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-4">
          <Stat label="Stored telemetry (all sources)" value={storedCount.toLocaleString()} />
          <Stat label="Simulator readings in chart window" value={selected.length.toLocaleString()} />
          <Stat label="Equipment reporting" value={new Set(selected.map((reading) => reading.asset_id)).size.toString()} />
          <Stat label="Abnormal readings in window" value={abnormalCount.toLocaleString()} />
        </div>
        <div className="mt-5 grid gap-4 md:grid-cols-2">
          {parameters.map((parameter) => {
            const values = chronological.flatMap((reading) => {
              const value = reading.parameters[parameter]
              return value === undefined ? [] : [{ value, abnormal: reading.abnormal }]
            })
            const min = Math.min(...values.map((item) => item.value))
            const max = Math.max(...values.map((item) => item.value))
            const mean = values.reduce((sum, item) => sum + item.value, 0) / values.length
            const width = 420
            const height = 100
            const span = max - min || 1
            const points = values.map((item, index) => `${(index / Math.max(values.length - 1, 1)) * width},${height - ((item.value - min) / span) * (height - 12) - 6}`).join(' ')
            const unit = selected.find((reading) => reading.units[parameter])?.units[parameter] ?? ''
            return <section key={parameter} className="rounded-md border border-slate-200 p-3">
              <div className="flex items-baseline justify-between gap-2"><h3 className="text-sm font-semibold text-slate-800">{parameter} <span className="font-normal text-slate-500">{unit}</span></h3><span className="text-xs text-slate-500">now {selected[0].parameters[parameter] ?? '—'} · avg {mean.toFixed(2)} · min/max {min.toFixed(2)} / {max.toFixed(2)}</span></div>
              <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`${parameter} recent trend`} className="mt-2 h-28 w-full overflow-visible">
                <line x1="0" y1="94" x2={width} y2="94" stroke="#e2e8f0" />
                <polyline points={points} fill="none" stroke="#16845b" strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" />
              </svg>
              <div className="flex justify-between text-[11px] text-slate-400"><span>min {min.toFixed(2)}</span><span>{values.length} recent samples</span><span>max {max.toFixed(2)}</span></div>
            </section>
          })}
        </div>
        <div className="mt-5 overflow-x-auto rounded-md border border-slate-200">
          <table className="w-full min-w-max text-right text-sm tabular-nums">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-3 py-2 text-left">Reading time</th><th className="px-3 py-2 text-left">Equipment / point</th>{parameters.map((parameter) => <th key={parameter} className="px-3 py-2">{parameter}</th>)}<th className="px-3 py-2 text-left">Status</th></tr></thead>
            <tbody>{recent.map((reading) => <tr key={reading.id} className="border-t border-slate-100"><td className="px-3 py-2 text-left">{new Date(reading.timestamp).toLocaleString()}</td><td className="px-3 py-2 text-left">{reading.asset_name} · {reading.location}</td>{parameters.map((parameter) => <td key={parameter} className="px-3 py-2">{reading.parameters[parameter] ?? '—'} {reading.units[parameter] ?? ''}</td>)}<td className={`px-3 py-2 text-left font-medium ${reading.abnormal ? 'text-amber-700' : 'text-emerald-700'}`}>{reading.abnormal ? 'Threshold alert' : 'Normal'}</td></tr>)}</tbody>
          </table>
        </div>
      </>}
    </Card>
  )
}

function QualityReportView({ report }: { report: QualityReport }) {
  return (
    <div className="mt-3 text-sm">
      <p className={report.valid ? 'font-medium text-emerald-700' : 'font-medium text-red-700'}>
        {report.valid ? 'Passed validation' : 'Failed validation'}: {report.row_count} rows,{' '}
        {report.column_count} columns, {report.duplicate_rows} duplicate rows
      </p>
      {report.issues.length > 0 && (
        <ul className="mt-2 space-y-1">
          {report.issues.map((issue, i) => (
            <li key={i} className="flex gap-2">
              <span
                className={`rounded px-1.5 text-xs font-medium ${
                  issue.severity === 'error' ? 'bg-red-100 text-red-800' : 'bg-amber-100 text-amber-800'
                }`}
              >
                {issue.severity}
              </span>
              <span className="text-slate-700">{issue.message}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

function UploadPanel({ onUploaded }: { onUploaded: (dataset: DatasetInfo) => void }) {
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [report, setReport] = useState<QualityReport | null>(null)

  const onChange = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    setBusy(true)
    setMessage(null)
    setReport(null)
    try {
      const result = await uploadDataset(file)
      setReport(result.report)
      if (result.ok) {
        setMessage(`Stored as dataset ${result.dataset.dataset_id}.`)
        onUploaded(result.dataset)
      } else {
        setMessage(result.detail)
      }
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Upload failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card title="Upload a CSV" subtitle="Same columns as AI4I 2020. The file is validated before it is stored.">
      <input
        type="file"
        accept=".csv,text/csv"
        disabled={busy}
        onChange={onChange}
        className="text-sm file:mr-3 file:rounded-md file:border file:border-slate-300 file:bg-white file:px-3 file:py-1.5 file:text-sm file:font-medium"
      />
      {busy && <p className="mt-2 text-sm text-slate-500">Validating…</p>}
      {message && <p className="mt-2 text-sm text-slate-700">{message}</p>}
      {report && <QualityReportView report={report} />}
    </Card>
  )
}

function EdaView({ eda }: { eda: EdaBundle }) {
  const { summary, correlations, distributions, failures } = eda
  const classLegend = [
    { label: 'No failure', color: COLORS.noFailure },
    { label: 'Machine failure', color: COLORS.failure },
  ]
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="Rows" value={summary.row_count.toLocaleString()} />
        <Stat label="Machine failures" value={summary.machine_failure_count.toLocaleString()} />
        <Stat label="Failure rate" value={pct(summary.machine_failure_rate)} />
        <Stat
          label="Product types L / M / H"
          value={['L', 'M', 'H'].map((t) => summary.product_type_counts[t] ?? 0).join(' / ')}
        />
      </div>
      <p className="text-sm text-slate-500">
        AI4I 2020 is a synthetic dataset with independent rows and no timestamps, so it supports
        classification and anomaly detection but not time-series or remaining-useful-life models.
      </p>

      <Card title="Feature statistics">
        <div className="overflow-x-auto">
          <table className="w-full text-right text-sm tabular-nums">
            <thead className="text-xs text-slate-500">
              <tr>
                <th className="py-1 text-left font-medium">Feature</th>
                {['Mean', 'Std', 'Min', 'P25', 'Median', 'P75', 'Max', 'Skew'].map((h) => (
                  <th key={h} className="px-2 py-1 font-medium">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="text-slate-800">
              {summary.features.map((f) => (
                <tr key={f.feature} className="border-t border-slate-100">
                  <td className="py-1 text-left">
                    {LABELS[f.feature]} <span className="text-slate-400">({f.unit})</span>
                  </td>
                  {[f.mean, f.std, f.min, f.p25, f.median, f.p75, f.max, f.skewness].map((v, i) => (
                    <td key={i} className="px-2 py-1">
                      {v.toFixed(2)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card
        title="Distributions by class"
        subtitle="Share of each class's rows per bin, so the small failure class stays visible. Hover a bin for counts."
      >
        <Legend items={classLegend} />
        <div className="mt-3 grid gap-6 md:grid-cols-2">
          {distributions.features.map((f) => (
            <div key={f.feature}>
              <h3 className="text-sm font-medium text-slate-700">{LABELS[f.feature]}</h3>
              <ClassHistogram edges={f.bin_edges} countsA={f.counts_no_failure} countsB={f.counts_failure} unit={f.unit} />
            </div>
          ))}
        </div>
      </Card>

      <Card title="Box plots by class" subtitle="Box = interquartile range, line = median, whiskers = 1.5 × IQR.">
        <div className="grid gap-6 md:grid-cols-2">
          {distributions.features.map((f) => (
            <div key={f.feature}>
              <h3 className="text-sm font-medium text-slate-700">
                {LABELS[f.feature]} <span className="font-normal text-slate-400">({f.unit})</span>
              </h3>
              <BoxPlots
                unit={f.unit}
                rows={[
                  { label: 'No failure', color: COLORS.noFailure, box: f.box_no_failure },
                  ...(f.box_failure ? [{ label: 'Failure', color: COLORS.failure, box: f.box_failure }] : []),
                ]}
              />
            </div>
          ))}
        </div>
      </Card>

      <Card
        title={`Correlation heatmap (${correlations.method})`}
        subtitle="Blue = negative, red = positive. Failure-type flags are shown for context only; they are labels, never model inputs."
      >
        <CorrelationHeatmap columns={correlations.columns} labels={LABELS} matrix={correlations.matrix} />
      </Card>

      <div className="grid gap-6 md:grid-cols-2">
        <Card title="Failures by failure type" subtitle="Rows flagged with each failure mode.">
          <HorizontalBars
            format={(v) => v.toLocaleString()}
            items={failures.failure_types.map((t) => ({
              label: `${t.code} · ${t.name}`,
              value: t.count,
              tooltip: `${t.name}: ${t.count} rows, ${pct(t.rate)} of all rows, ${pct(t.share_of_failures, 1)} of machine failures`,
            }))}
          />
          <p className="mt-3 text-xs text-slate-500">
            {failures.rows_with_multiple_failure_types} rows have more than one failure type.{' '}
            {failures.failure_without_type} failures have no type flag and {failures.type_without_failure} rows have a
            type flag without a machine failure (kept as-is).
          </p>
        </Card>
        <Card title="Failure rate by product type" subtitle="L = low, M = medium, H = high quality variant.">
          <HorizontalBars
            format={(v) => pct(v)}
            items={failures.by_product_type.map((p) => ({
              label: `Type ${p.product_type}`,
              value: p.failure_rate,
              tooltip: `Type ${p.product_type}: ${p.failures} failures in ${p.rows} rows`,
            }))}
          />
        </Card>
      </div>
    </div>
  )
}

type EdaState =
  | { kind: 'loading' }
  | { kind: 'ok'; data: EdaBundle }
  | { kind: 'error'; message: string }

export default function EdaPage() {
  const [datasets, setDatasets] = useState<DatasetInfo[] | null>(null)
  const [datasetId, setDatasetId] = useState('ai4i2020')
  const [state, setState] = useState<EdaState>({ kind: 'loading' })
  const [refresh, setRefresh] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    fetchDatasets(controller.signal)
      .then(setDatasets)
      .catch(() => {
        if (!controller.signal.aborted) setDatasets([])
      })
    return () => controller.abort()
  }, [refresh])

  useEffect(() => {
    const controller = new AbortController()
    fetchEda(datasetId, controller.signal)
      .then((data) => setState({ kind: 'ok', data }))
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        const message =
          error instanceof ApiError || error instanceof Error ? error.message : 'Could not load EDA'
        setState({ kind: 'error', message })
      })
    return () => controller.abort()
  }, [datasetId, refresh])

  const selected = datasets?.find((d) => d.dataset_id === datasetId)

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Data and EDA</h2>
          {selected && (
            <p className="font-mono text-xs text-slate-500" title="SHA-256 of the dataset file">
              version {selected.version.slice(0, 12)}
            </p>
          )}
        </div>
        <label className="text-sm text-slate-600">
          Dataset{' '}
          <select
            value={datasetId}
            onChange={(e) => {
              setState({ kind: 'loading' })
              setDatasetId(e.target.value)
            }}
            className="ml-1 rounded-md border border-slate-300 bg-white px-2 py-1 text-sm"
          >
            {!datasets?.some((d) => d.dataset_id === 'ai4i2020') && <option value="ai4i2020">ai4i2020</option>}
            {datasets?.map((d) => (
              <option key={d.dataset_id} value={d.dataset_id}>
                {d.source === 'ai4i2020' ? 'AI4I 2020' : `Upload ${d.dataset_id}`}
              </option>
            ))}
          </select>
        </label>
      </div>

      <LiveSimulatorAnalysis />

      <UploadPanel
        onUploaded={(dataset) => {
          setState({ kind: 'loading' })
          setDatasetId(dataset.dataset_id)
          setRefresh((n) => n + 1)
        }}
      />

      {state.kind === 'loading' && <p className="text-slate-500">Computing EDA…</p>}
      {state.kind === 'error' && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800">{state.message}</div>
      )}
      {state.kind === 'ok' && <EdaView eda={state.data} />}
    </div>
  )
}
