import { useEffect, useState } from 'react'
import { fetchHealth, type HealthResponse } from '../api/client'

type State =
  | { kind: 'loading' }
  | { kind: 'ok'; data: HealthResponse; checkedAt: Date }
  | { kind: 'error'; message: string; checkedAt: Date }

export default function HealthStatus() {
  const [state, setState] = useState<State>({ kind: 'loading' })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    fetchHealth(controller.signal)
      .then((data) => setState({ kind: 'ok', data, checkedAt: new Date() }))
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        const message = error instanceof Error ? error.message : 'Unknown error'
        setState({ kind: 'error', message, checkedAt: new Date() })
      })
    return () => controller.abort()
  }, [attempt])

  const recheck = () => {
    setState({ kind: 'loading' })
    setAttempt((n) => n + 1)
  }

  return (
    <section className="rounded-lg border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-slate-900">Backend status</h2>
        <button
          type="button"
          onClick={recheck}
          className="rounded-md border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          Check again
        </button>
      </div>

      <div className="mt-4" aria-live="polite">
        {state.kind === 'loading' && <p className="text-slate-500">Checking /health…</p>}

        {state.kind === 'ok' && (
          <div>
            <p className="flex items-center gap-2 font-medium text-emerald-700">
              <span className="inline-block h-2.5 w-2.5 rounded-full bg-emerald-500" />
              Backend is {state.data.status}
            </p>
            <dl className="mt-3 grid grid-cols-[max-content_1fr] gap-x-6 gap-y-1 text-sm">
              <dt className="text-slate-500">Service</dt>
              <dd className="text-slate-900">{state.data.service}</dd>
              <dt className="text-slate-500">Version</dt>
              <dd className="text-slate-900">{state.data.version}</dd>
              <dt className="text-slate-500">Environment</dt>
              <dd className="text-slate-900">{state.data.environment}</dd>
              <dt className="text-slate-500">Checked at</dt>
              <dd className="text-slate-900">{state.checkedAt.toLocaleTimeString()}</dd>
            </dl>
          </div>
        )}

        {state.kind === 'error' && (
          <div>
            <p className="flex items-center gap-2 font-medium text-red-700">
              <span className="inline-block h-2.5 w-2.5 rounded-full bg-red-500" />
              Backend unreachable
            </p>
            <p className="mt-2 text-sm text-slate-600">{state.message}</p>
            <p className="mt-1 text-sm text-slate-500">
              Is the API running on port 8000? See the README for setup steps.
            </p>
          </div>
        )}
      </div>
    </section>
  )
}
