import { useState, type FormEvent } from 'react'
import { askAssistant, type AssistantReply } from '../api/client'

const PROMPTS = [
  'Summarize the current equipment condition',
  'What should I check if vibration is high?',
  'What should I inspect when gearbox temperature rises?',
]

export default function AssistantPage() {
  const [question, setQuestion] = useState('')
  const [reply, setReply] = useState<AssistantReply | null>(null)
  const [asked, setAsked] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit(event?: FormEvent, preset?: string) {
    event?.preventDefault()
    const prompt = (preset ?? question).trim()
    if (!prompt || loading) return
    setQuestion(prompt)
    setAsked(prompt)
    setLoading(true)
    setError(null)
    try {
      setReply(await askAssistant(prompt))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not get an answer')
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="assistant-page mx-auto max-w-4xl space-y-6">
      <header>
        <h2 className="text-2xl font-semibold text-slate-900">RAG equipment assistant</h2>
        <p className="mt-1 text-sm text-slate-600">Ask about current gearbox condition and maintenance checks. Answers use the latest stored telemetry and retrieved prototype guidance.</p>
      </header>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <p className="mb-3 text-sm font-semibold text-slate-800">Quick questions</p>
        <div className="flex flex-wrap gap-2">
          {PROMPTS.map((prompt) => <button key={prompt} type="button" disabled={loading} onClick={() => void submit(undefined, prompt)} className="rounded-full border border-slate-300 px-3 py-2 text-left text-sm text-slate-700 hover:border-sky-500 hover:text-sky-700 disabled:opacity-50">{prompt}</button>)}
        </div>
        <form className="mt-5 flex flex-col gap-3 sm:flex-row" onSubmit={(event) => void submit(event)}>
          <textarea value={question} onChange={(event) => setQuestion(event.target.value)} rows={3} maxLength={2000} placeholder="Ask about readings, possible checks, preventive care, or the guidance…" className="min-w-0 flex-1 resize-y rounded-lg border border-slate-300 p-3 text-sm outline-none focus:border-sky-500 focus:ring-2 focus:ring-sky-100" />
          <button type="submit" disabled={loading || !question.trim()} className="self-end rounded-lg bg-sky-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-sky-700 disabled:cursor-not-allowed disabled:opacity-50">{loading ? 'Analyzing…' : 'Ask'}</button>
        </form>
      </div>

      {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800">{error}. Check that the backend is running.</div>}
      {reply && <article className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div><p className="text-xs font-semibold uppercase tracking-wide text-slate-500">You asked</p><p className="mt-1 font-medium text-slate-900">{asked}</p></div>
          <span className="rounded-full bg-slate-100 px-3 py-1 text-xs text-slate-600">{reply.mode}</span>
        </div>
        {reply.asset_name && <div className={`rounded-lg p-3 text-sm ${reply.abnormal ? 'border border-amber-200 bg-amber-50 text-amber-900' : 'border border-emerald-200 bg-emerald-50 text-emerald-900'}`}><span className="font-semibold">{reply.asset_name}</span> · {reply.abnormal ? 'Threshold marker exceeded' : 'Within configured prototype thresholds'}{reply.current_readings && <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1">{Object.entries(reply.current_readings).map(([key, value]) => <span key={key}>{key}: {value} {reply.units?.[key] ?? ''}</span>)}</div>}</div>}
        <div><h3 className="font-semibold text-slate-900">Assistant response</h3><p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-slate-700">{reply.answer}</p></div>
        <div><h3 className="font-semibold text-slate-900">Retrieved guidance</h3><div className="mt-2 space-y-3">{reply.sources.map((source, index) => <div key={`${source.title}-${source.section}-${index}`} className="rounded-lg border border-slate-200 bg-slate-50 p-3"><p className="text-xs font-semibold text-sky-800">{source.title} · {source.section}</p><p className="mt-1 text-sm leading-5 text-slate-700">{source.excerpt}</p></div>)}</div></div>
        <p className="text-xs text-amber-800">Prototype decision support only. Guidance is generic, not an approved site manual or diagnosis. A qualified person must review actions and site safety procedures.</p>
      </article>}
    </section>
  )
}
