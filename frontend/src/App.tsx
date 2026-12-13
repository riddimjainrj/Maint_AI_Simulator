import { useState } from 'react'
import AssistantPage from './pages/AssistantPage'
import DashboardPage from './pages/DashboardPage'
import EdaPage from './pages/EdaPage'
import TelemetryPage from './pages/TelemetryPage'

const PAGES = [
  { id: 'overview', label: 'Overview', hint: 'Plant snapshot', icon: 'grid' },
  { id: 'telemetry', label: 'Readings & reports', hint: 'Signals and events', icon: 'wave' },
  { id: 'eda', label: 'Data & EDA', hint: 'Explore datasets', icon: 'chart' },
  { id: 'assistant', label: 'RAG assistant', hint: 'Ask your equipment', icon: 'spark' },
] as const
type PageId = (typeof PAGES)[number]['id']

const PAGE_COPY: Record<PageId, { eyebrow: string; title: string; sub: string }> = {
  overview: { eyebrow: 'Reliability workspace', title: 'Equipment overview', sub: 'One clear view of condition, signals, and next actions.' },
  telemetry: { eyebrow: 'Plant signals', title: 'Readings & reports', sub: 'Follow incoming measurements and review generated maintenance drafts.' },
  eda: { eyebrow: 'Data laboratory', title: 'Data & EDA', sub: 'Inspect and validate the data behind your models.' },
  assistant: { eyebrow: 'Knowledge workspace', title: 'RAG assistant', sub: 'Ask questions with retrieved equipment guidance and live context.' },
}

function initialPage(): PageId {
  const hash = window.location.hash.replace('#', '')
  if (hash === 'status') return 'overview'
  return PAGES.some((p) => p.id === hash) ? (hash as PageId) : 'overview'
}

function Icon({ name, size = 19 }: { name: string; size?: number }) {
  const paths: Record<string, string> = {
    grid: 'M3.5 3.5h6v6h-6z M14.5 3.5h6v6h-6z M3.5 14.5h6v6h-6z M14.5 14.5h6v6h-6z',
    pulse: 'M3 12h4l2.3-6 4.4 12 2.3-6H21',
    wave: 'M3 7.5c2.2 0 2.2 9 4.5 9s2.2-9 4.5-9 2.2 9 4.5 9 2.2-9 4.5-9',
    chart: 'M4 19V5 M4 19h17 M8 15l3-4 3 2 5-7',
    spark: 'm12 3 1.9 5.8L20 11l-6.1 2.2L12 19l-2-5.8L4 11l6-2.2L12 3z M19 14l.9 2.1L22 17l-2.1.9L19 20l-.9-2.1L16 17l2.1-.9L19 14z',
    chevron: 'm9 18 6-6-6-6',
    menu: 'M4 6h16M4 12h16M4 18h16',
  }
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[name] ?? paths.grid} /></svg>
}

function Brand() {
  return <div className="flex items-center gap-3">
    <div className="brand-mark"><span /><span /><span /></div>
    <div><p className="text-[15px] font-bold tracking-tight text-white">Maint<span className="text-emerald-300">AI</span></p><p className="mt-0.5 text-[10px] font-semibold uppercase tracking-[.2em] text-slate-400">Reliability cloud</p></div>
  </div>
}

export default function App() {
  const [page, setPage] = useState<PageId>(initialPage)
  const [mobileMenu, setMobileMenu] = useState(false)
  const go = (id: PageId) => { window.location.hash = id; setPage(id); setMobileMenu(false) }
  const copy = PAGE_COPY[page]
  const simulatorUrl = import.meta.env.VITE_SIMULATOR_HOST
    ? `https://${import.meta.env.VITE_SIMULATOR_HOST}`
    : window.location.protocol + '//' + window.location.hostname + ':' + (import.meta.env.VITE_SIMULATOR_PORT || '8091')

  return <div className="app-shell">
    <aside className={`app-sidebar ${mobileMenu ? 'sidebar-open' : ''}`}>
      <Brand />
      <div className="workspace-switcher"><span className="workspace-dot" /><span><small>ACTIVE WORKSPACE</small><strong>COREX · VJNR</strong></span><span className="workspace-caret">⌄</span></div>
      <p className="nav-caption">WORKSPACE</p>
      <nav className="side-nav" aria-label="Main navigation">
        {PAGES.map((p) => <button key={p.id} type="button" onClick={() => go(p.id)} aria-current={page === p.id ? 'page' : undefined} className={`nav-link ${page === p.id ? 'nav-link-active' : ''}`}>
          <span className="nav-icon"><Icon name={p.icon} /></span><span className="nav-copy"><strong>{p.label}</strong><small>{p.hint}</small></span>{page === p.id && <span className="nav-indicator" />}
        </button>)}
        <div className="nav-caption">DATA GENERATOR</div>
        <a className="nav-link simulator-external-link" href={simulatorUrl} target="_blank" rel="noreferrer" aria-label="Open the separate simulator website">
          <span className="nav-icon"><Icon name="pulse" /></span><span className="nav-copy"><strong>Open simulator</strong><small>Separate streaming site</small></span><span className="external-arrow" aria-hidden="true">↗</span>
        </a>
      </nav>
      <div className="sidebar-bottom">
        <div className="safety-note"><span className="safety-icon">!</span><span><strong>Human review required</strong><small>AI recommendations are drafts</small></span></div>
        <div className="profile-row"><div className="profile-avatar">M</div><span><strong>MaintAI Prototype</strong><small>Industrial decision support</small></span><span className="profile-dots">···</span></div>
      </div>
    </aside>

    <div className="app-content">
      <header className="topbar">
        <button className="mobile-menu" type="button" onClick={() => setMobileMenu((open) => !open)} aria-label="Toggle navigation"><Icon name="menu" /></button>
        <div className="topbar-crumb"><span>Workspace</span><Icon name="chevron" size={14} /><strong>{copy.title}</strong></div>
        <div className="topbar-right"><span className="prototype-pill"><span /> PROTOTYPE</span><span className="topbar-divider" /><span className="plant-label">JSW VJNR COREX-1&2</span><div className="topbar-avatar">A</div></div>
      </header>
      <main className="page-main">
        <div className="page-intro"><div><p className="page-eyebrow">{copy.eyebrow}</p><h1>{copy.title}</h1><p className="page-description">{copy.sub}</p></div><div className="page-intro-side"><span className="review-pill">DECISION SUPPORT <span>·</span> HUMAN APPROVAL</span></div></div>
        <div className="page-content">
          {page === 'overview' && <DashboardPage onNavigate={go} />}
          {page === 'eda' && <EdaPage />}
          {page === 'telemetry' && <TelemetryPage />}
          {page === 'assistant' && <AssistantPage />}
        </div>
        <footer className="page-footer"><span>MaintAI · Equipment decision intelligence</span><span>Prototype environment <i /></span></footer>
      </main>
    </div>
  </div>
}
