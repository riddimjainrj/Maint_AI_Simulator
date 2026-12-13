// Base URL for the backend API. Empty means "same origin", which works with
// the Vite dev proxy (see vite.config.ts) and with a reverse proxy in production.
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

export interface HealthResponse {
  status: string
  service: string
  version: string
  environment: string
}

export async function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE_URL}/health`, { signal })
  if (!response.ok) {
    throw new Error(`Health check failed with HTTP ${response.status}`)
  }
  return (await response.json()) as HealthResponse
}

// ---------------------------------------------------------------------------
// Datasets and EDA (/api/v1/datasets, /api/v1/eda)
// ---------------------------------------------------------------------------

export class ApiError extends Error {
  status: number
  body: unknown

  constructor(status: number, message: string, body: unknown) {
    super(message)
    this.status = status
    this.body = body
  }
}

async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, { signal })
  const body: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const detail =
      body && typeof body === 'object' && 'detail' in body && typeof body.detail === 'string'
        ? body.detail
        : `HTTP ${response.status}`
    throw new ApiError(response.status, detail, body)
  }
  return body as T
}

export interface DatasetInfo {
  dataset_id: string
  source: 'ai4i2020' | 'upload'
  version: string
  size_bytes: number
}

export interface ValidationIssue {
  severity: 'error' | 'warning'
  code: string
  message: string
  column: string | null
  count: number | null
}

export interface QualityReport {
  valid: boolean
  row_count: number
  column_count: number
  missing_columns: string[]
  extra_columns: string[]
  missing_values: Record<string, number>
  duplicate_rows: number
  duplicate_ids: number
  invalid_values: Record<string, number>
  out_of_range: Record<string, number>
  label_consistency: { failure_without_type: number; type_without_failure: number } | null
  issues: ValidationIssue[]
}

export interface FeatureStats {
  feature: string
  unit: string
  count: number
  mean: number
  std: number
  min: number
  p25: number
  median: number
  p75: number
  max: number
  skewness: number
}

export interface DatasetSummary {
  row_count: number
  machine_failure_count: number
  machine_failure_rate: number
  product_type_counts: Record<string, number>
  has_timestamps: boolean
  features: FeatureStats[]
}

export interface CorrelationMatrix {
  method: 'pearson' | 'spearman'
  columns: string[]
  matrix: number[][]
}

export interface BoxStats {
  count: number
  q1: number
  median: number
  q3: number
  whisker_low: number
  whisker_high: number
  outlier_count: number
  mean: number
}

export interface FeatureDistribution {
  feature: string
  unit: string
  bin_edges: number[]
  counts_no_failure: number[]
  counts_failure: number[]
  box_no_failure: BoxStats
  box_failure: BoxStats | null
}

export interface Distributions {
  bins: number
  features: FeatureDistribution[]
}

export interface FailureBreakdown {
  row_count: number
  machine_failure_count: number
  machine_failure_rate: number
  failure_types: { code: string; name: string; count: number; rate: number; share_of_failures: number }[]
  by_product_type: { product_type: string; rows: number; failures: number; failure_rate: number }[]
  rows_with_multiple_failure_types: number
  failure_without_type: number
  type_without_failure: number
}

export interface EdaBundle {
  summary: DatasetSummary
  correlations: CorrelationMatrix
  distributions: Distributions
  failures: FailureBreakdown
}

export async function fetchDatasets(signal?: AbortSignal): Promise<DatasetInfo[]> {
  const body = await getJson<{ datasets: DatasetInfo[] }>('/api/v1/datasets', signal)
  return body.datasets
}

export async function fetchEda(datasetId: string, signal?: AbortSignal): Promise<EdaBundle> {
  const q = `dataset_id=${encodeURIComponent(datasetId)}`
  const [summary, correlations, distributions, failures] = await Promise.all([
    getJson<DatasetSummary>(`/api/v1/eda/summary?${q}`, signal),
    getJson<CorrelationMatrix>(`/api/v1/eda/correlations?${q}`, signal),
    getJson<Distributions>(`/api/v1/eda/distributions?${q}&bins=30`, signal),
    getJson<FailureBreakdown>(`/api/v1/eda/failures?${q}`, signal),
  ])
  return { summary, correlations, distributions, failures }
}

export type UploadResult =
  | { ok: true; dataset: DatasetInfo; report: QualityReport }
  | { ok: false; detail: string; report: QualityReport | null }

export async function uploadDataset(file: File): Promise<UploadResult> {
  const form = new FormData()
  form.append('file', file)
  const response = await fetch(`${API_BASE_URL}/api/v1/datasets/upload`, {
    method: 'POST',
    body: form,
  })
  const body = (await response.json().catch(() => ({}))) as {
    dataset?: DatasetInfo
    report?: QualityReport
    detail?: unknown
  }
  if (response.ok && body.dataset && body.report) {
    return { ok: true, dataset: body.dataset, report: body.report }
  }
  return {
    ok: false,
    detail: typeof body.detail === 'string' ? body.detail : `HTTP ${response.status}`,
    report: body.report ?? null,
  }
}

// ---------------------------------------------------------------------------
// Equipment telemetry (/api/v1/telemetry)
// ---------------------------------------------------------------------------

export interface TelemetryReading {
  id: string
  received_at: string
  timestamp: string
  asset_id: string
  asset_name: string
  site: string | null
  location: string
  source: 'simulation' | 'field'
  parameters: Record<string, number>
  units: Record<string, string>
  abnormal: boolean
  threshold_hits: { parameter: string; value: number; threshold: number; unit: string | null }[]
}

export async function fetchTelemetryReadings(
  limit = 100,
  assetId?: string,
  signal?: AbortSignal,
): Promise<{ readings: TelemetryReading[]; totalCount: number }> {
  const query = new URLSearchParams({ limit: String(limit) })
  if (assetId) query.set('asset_id', assetId)
  const body = await getJson<{ readings: TelemetryReading[]; count: number; total_count: number }>(
    `/api/v1/telemetry/readings?${query.toString()}`,
    signal,
  )
  return { readings: body.readings, totalCount: body.total_count }
}

export type TelemetryConnectionState = 'connecting' | 'connected' | 'reconnecting' | 'closed'

export function subscribeTelemetryReadings(
  onReading: (reading: TelemetryReading) => void,
  onState?: (state: TelemetryConnectionState) => void,
  assetId?: string,
): () => void {
  const query = assetId ? `?asset_id=${encodeURIComponent(assetId)}` : ''
  const url = new URL(`${API_BASE_URL}/api/v1/telemetry/stream${query}`, window.location.origin)
  const source = new EventSource(url)
  onState?.('connecting')
  source.onopen = () => onState?.('connected')
  source.onerror = () => onState?.(source.readyState === EventSource.CLOSED ? 'closed' : 'reconnecting')
  source.addEventListener('telemetry', (event) => {
    try {
      onReading(JSON.parse((event as MessageEvent<string>).data) as TelemetryReading)
    } catch {
      // Ignore malformed stream messages and keep the connection available.
    }
  })
  return () => {
    source.close()
    onState?.('closed')
  }
}

export type NewTelemetryReading = Omit<TelemetryReading, 'id' | 'received_at' | 'abnormal' | 'threshold_hits'>

export interface MaintenanceReport {
  id: string
  created_at: string
  updated_at: string
  asset_id: string
  asset_name: string
  status: 'active' | 'cleared'
  summary: string
  observations: { location: string; observed_at: string; hits: TelemetryReading['threshold_hits'] }[]
  recommended_checks: string[]
}

export interface TelemetryIngestResult {
  reading: TelemetryReading
  report_generated: boolean
  report: MaintenanceReport | null
}

export async function postTelemetryReading(reading: NewTelemetryReading): Promise<TelemetryIngestResult> {
  const response = await fetch(`${API_BASE_URL}/api/v1/telemetry/readings`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(reading),
  })
  const body: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const detail =
      body && typeof body === 'object' && 'detail' in body && typeof body.detail === 'string'
        ? body.detail
        : `HTTP ${response.status}`
    throw new ApiError(response.status, detail, body)
  }
  return body as TelemetryIngestResult
}

export async function fetchMaintenanceReports(limit = 20, signal?: AbortSignal): Promise<MaintenanceReport[]> {
  const body = await getJson<{ reports: MaintenanceReport[]; count: number }>(`/api/v1/telemetry/reports?limit=${limit}`, signal)
  return body.reports
}

export interface AssistantSource {
  title: string
  section: string
  excerpt: string
}

export interface AssistantReply {
  answer: string
  mode: string
  asset_id: string | null
  asset_name: string | null
  current_readings: Record<string, number> | null
  units: Record<string, string> | null
  abnormal: boolean
  threshold_hits: { parameter: string; value: number; threshold: number; unit: string | null }[]
  sources: AssistantSource[]
}

export async function askAssistant(question: string, assetId?: string): Promise<AssistantReply> {
  const response = await fetch(`${API_BASE_URL}/api/v1/assistant/chat`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ question, asset_id: assetId }),
  })
  const body: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = body && typeof body === 'object' && 'detail' in body && typeof body.detail === 'string'
      ? body.detail
      : `HTTP ${response.status}`
    throw new ApiError(response.status, detail, body)
  }
  return body as AssistantReply
}
