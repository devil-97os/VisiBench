import { lazy, Suspense, useState } from 'react'
import { Capability, Adapt } from './components/Research'
const Dashboard = lazy(() => import('./components/Dashboard'))
import Factory from './components/Factory'
import Playground from './components/Playground'
import type { Choice } from './components/studioClient'
import ExperimentExplorer from './components/ExperimentExplorer'
import {
  ScanEye,
  LayoutDashboard,
  Database,
  FlaskConical,
  ChartNoAxesCombined,
  BrainCircuit,
  Layers3,
  Settings,
  ChevronLeft,
  ChevronRight,
  Code2,
  CircleHelp,
  Menu,
} from 'lucide-react'

type Page =
  | 'overview'
  | 'factory'
  | 'playground'
  | 'experiments'
  | 'analysis'
  | 'adapt'
  | 'settings'

const navigation = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'factory', label: 'Dataset Factory', icon: Database },
  { id: 'playground', label: 'AI Playground', icon: FlaskConical },
  { id: 'experiments', label: 'Experiments', icon: Layers3 },
  { id: 'analysis', label: 'Capability Analysis', icon: ChartNoAxesCombined },
  { id: 'adapt', label: 'VisiBench Adapt', icon: BrainCircuit },
] as const

const pageDetails: Record<Page, { title: string; description: string }> = {
  overview: {
    title: 'Overview',
    description: 'Inspect recorded visual reasoning evaluations across AI models.',
  },
  factory: {
    title: 'Dataset Factory',
    description: 'Generate and explore synthetic visual reasoning tasks.',
  },
  playground: {
    title: 'AI Playground',
    description: 'Create visual tasks and test individual AI models.',
  },
  experiments: {
    title: 'Experiments',
    description: 'Inspect benchmark runs, predictions and verified answers.',
  },
  analysis: {
    title: 'Capability Analysis',
    description: 'Discover model strengths, weaknesses and performance gaps.',
  },
  adapt: {
    title: 'VisiBench Adapt',
    description: 'Improve local models through targeted fine-tuning.',
  },
  settings: {
    title: 'Settings',
    description: 'Manage model configurations and application preferences.',
  },
}

function App() {
  const [page, setPage] = useState<Page>('overview')
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [choice,setChoice]=useState<Choice>()

  const [sample,setSample]=useState(''),[study,setStudy]=useState('pilot01')

  function navigate(nextPage: Page) {
    setPage(nextPage)
    setMobileOpen(false)
  }

  return (
    <div className="flex min-h-screen bg-app-bg text-app-text">

      {mobileOpen && (
        <button
          aria-label="Close navigation"
          onClick={() => setMobileOpen(false)}
          className="fixed inset-0 z-40 bg-black/60 lg:hidden"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-50 flex flex-col
          border-r border-app-border bg-app-sidebar
          transition-all duration-200 lg:sticky lg:top-0 lg:h-screen
          ${collapsed ? 'w-[76px]' : 'w-[250px]'}
          ${mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}`}
      >
        <div className="flex h-20 items-center gap-3 px-5">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-app-accent/10 text-app-accent">
            <ScanEye size={25} />
          </div>

          {!collapsed && (
            <div>
              <div className="text-xl font-bold tracking-tight">
                Visi<span className="text-app-accent">Bench</span>
              </div>
              <div className="text-[10px] tracking-[0.15em] text-app-muted">
                VISUAL INTELLIGENCE LAB
              </div>
            </div>
          )}
        </div>

        <div className="flex-1 overflow-y-auto px-3 py-5">
          {!collapsed && (
            <p className="mb-3 px-3 text-[10px] font-semibold tracking-[0.18em] text-app-muted">
              WORKSPACE
            </p>
          )}

          <nav className="space-y-1">
            {navigation.map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                title={label}
                onClick={() => navigate(id)}
                className={`flex w-full items-center gap-3 rounded-lg px-3 py-3 text-sm
                  transition-colors
                  ${page === id
                    ? 'bg-app-accent/10 text-app-accent'
                    : 'text-app-muted hover:bg-white/5 hover:text-app-text'}
                  ${collapsed ? 'justify-center' : ''}`}
              >
                <Icon size={19} className="shrink-0" />
                {!collapsed && <span>{label}</span>}
              </button>
            ))}
          </nav>

          <div className="my-6 border-t border-app-border" />

          {!collapsed && (
            <p className="mb-3 px-3 text-[10px] font-semibold tracking-[0.18em] text-app-muted">
              SYSTEM
            </p>
          )}

          <button
            onClick={() => navigate('settings')}
            title="Settings"
            className={`flex w-full items-center gap-3 rounded-lg px-3 py-3 text-sm
              ${page === 'settings'
                ? 'bg-app-accent/10 text-app-accent'
                : 'text-app-muted hover:bg-white/5'}
              ${collapsed ? 'justify-center' : ''}`}
          >
            <Settings size={19} />
            {!collapsed && 'Settings'}
          </button>
        </div>

        <div className="border-t border-app-border p-3">
          {!collapsed && (
            <div className="mb-3 flex items-center gap-3 rounded-lg bg-app-hover p-3">
              <Code2 size={19} className="text-app-muted" />
              <div>
                <p className="text-xs font-medium">Open-source project</p>
                <p className="text-[10px] text-app-muted">
                  Innodata AI Hackathon
                </p>
              </div>
            </div>
          )}

          <button
            onClick={() => setCollapsed(!collapsed)}
            className="hidden w-full items-center justify-center gap-2 rounded-lg p-2 text-xs text-app-muted hover:bg-white/5 lg:flex"
          >
            {collapsed ? <ChevronRight size={18} /> : <ChevronLeft size={18} />}
            {!collapsed && 'Collapse sidebar'}
          </button>
        </div>
      </aside>

      <main className="min-w-0 flex-1">

        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-app-border bg-app-bg/95 px-5 backdrop-blur">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="text-app-muted lg:hidden"
              aria-label="Open navigation"
            >
              <Menu size={23} />
            </button>

            <span className="text-sm text-app-muted">Workspace</span>
            <ChevronRight size={14} className="text-app-muted/70" />
            <span className="text-sm font-medium">{pageDetails[page].title}</span>
          </div>

          <div className="flex items-center gap-5">
            <div className="flex items-center gap-2 text-xs text-app-muted">
              <span className="h-2 w-2 rounded-full bg-app-accent" />
              Diagnostic workspace
            </div>
            <CircleHelp size={19} className="text-app-muted" />
          </div>
        </header>

        <div className="mx-auto max-w-[1600px] p-5 md:p-8">

          <div className="mb-8">
            <p className="mb-2 text-xs font-medium tracking-[0.15em] text-app-accent">
              VISIBENCH / WORKSPACE
            </p>
            <h1 className="text-3xl font-semibold tracking-tight">
              {pageDetails[page].title}
            </h1>
            <p className="mt-2 text-sm text-app-muted">
              {pageDetails[page].description}
            </p>
          </div>

          {page === 'overview' ? (
            <Suspense fallback={<p>Loading recorded findings…</p>}><Dashboard /></Suspense>
          ) : page === 'factory' ? <Factory open={task=>{setChoice(task);navigate('playground')}}/> :
          page === 'playground' ? <Playground initial={choice}/> : page === 'experiments' ? (
            <ExperimentExplorer initial={sample} />
          ) : page==='analysis'?<Capability open={s=>{setSample(s);navigate('experiments')}} adapt={s=>{setStudy(s);navigate('adapt')}}/> :
          page==='adapt'?<Adapt initial={study}/> : (
            <section className="rounded-xl border border-app-border bg-app-surface p-5">
              <h2 className="text-lg font-medium">Local workspace settings</h2>
              <p className="mt-2 text-sm text-app-muted">The backend manages model availability and credentials. Choose inference settings for each request in AI Playground.</p>
              <button onClick={()=>navigate('playground')} className="mt-4 rounded-lg border border-app-border px-4 py-2 text-sm">Open AI Playground</button>
            </section>
          )}

          <footer className="mt-8 flex flex-wrap justify-between gap-2 text-[11px] text-app-muted/70">
            <span>VisiBench · Visual Task Factory</span>
            <span>Generate. Evaluate. Diagnose. Improve.</span>
          </footer>

        </div>
      </main>
    </div>
  )
}

export default App
