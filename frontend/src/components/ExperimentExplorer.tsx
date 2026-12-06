import { useEffect, useState } from 'react'
import { ChevronLeft, ChevronRight, Search, SlidersHorizontal, CheckCircle2, XCircle, ImageOff } from 'lucide-react'

type Response = { model_id: string; name: string; color: string; correct: boolean | null; raw_response: unknown; parsed_answer: unknown; reason: unknown; status: unknown; error: unknown; latency_seconds: number | null; [key: string]: unknown }
type Task = { id: string; sample_id: string; question: string; answer: unknown; answer_unit: string | null; difficulty: string | null; category: string | null; visual_type: string | null; domain: string | null; image_url: string | null; image_sha256: string; dataset_fingerprint: string; responses: Response[] }
type Model = { id: string; name: string; color: string }
type Payload = { models: Model[]; tasks: Task[] }
const display = (v: unknown): string => v == null ? '—' : typeof v === 'string' ? v : JSON.stringify(v)
const label = (v: string) => v.replaceAll('_', ' ')
const panel = 'rounded-xl border border-app-border bg-app-surface p-4 md:p-5'
const control = 'rounded-lg border border-app-border bg-app-bg px-3 py-2 text-sm text-app-text'

export default function ExperimentExplorer({initial=''}:{initial?:string}) {
  const [data, setData] = useState<Payload | null>(null)
  const [error, setError] = useState('')
  const [search, setSearch] = useState(initial)
  const [model, setModel] = useState('')
  const [difficulty, setDifficulty] = useState('')
  const [visual, setVisual] = useState('')
  const [category, setCategory] = useState('')
  const [outcome, setOutcome] = useState('all')
  const [advanced, setAdvanced] = useState(false)
  const [selected, setSelected] = useState('')
  const [zoom, setZoom] = useState(false)

  useEffect(() => {
    let active = true
    let timer: ReturnType<typeof setTimeout>
    const controller = new AbortController()
    async function load() {
      try {
        const response = await fetch('/api/explorer/tasks', { signal: controller.signal })
        if (!response.ok) throw new Error(`Explorer API returned ${response.status}`)
        const payload: Payload = await response.json()
        if (active) { setData(payload); setError('') }
      } catch (e) {
        if (active) setError(e instanceof Error ? e.message : 'Connection failed')
      } finally { if (active) timer = setTimeout(load, 5000) }
    }
    void load()
    return () => { active = false; clearTimeout(timer); controller.abort() }
  }, [])

  const all = data?.tasks ?? []
  const matches = (r: Response) => (!model || r.model_id === model) && (outcome === 'all' || (outcome === 'correct' ? r.correct === true : r.correct === false))
  const tasks = all.filter(t => (!difficulty || t.difficulty === difficulty) && (!visual || t.visual_type === visual) && (!category || t.category === category) && `${t.sample_id} ${t.question}`.toLowerCase().includes(search.toLowerCase()) && t.responses.some(matches))
  const index = Math.max(0, tasks.findIndex(t => t.id === selected))
  const task = tasks[index]
  const options = (field: 'difficulty' | 'visual_type' | 'category') => [...new Set(all.map(t => t[field]).filter((v): v is string => !!v))].sort()
  function changeTask(i: number) { if (tasks[i]) { setSelected(tasks[i].id); setZoom(false) } }
  function filterSelect(value: string, setter: (v: string) => void, values: string[], placeholder: string) {
    return <select aria-label={placeholder} className={control} value={value} onChange={e => { setter(e.target.value); setSelected(''); setZoom(false) }}><option value="">{placeholder}</option>{values.map(v => <option key={v} value={v}>{label(v)}</option>)}</select>
  }

  return <div className="space-y-4">
    {error && <div role="alert" className="rounded-lg border border-app-border p-3 text-sm text-app-warning">{error}{data ? ' — showing last saved data.' : ' — check FastAPI on port 8000.'}</div>}
    {!data && !error && <p className="text-app-muted">Loading predictions…</p>}
    <div className={panel}>
      <div className="flex flex-wrap items-center gap-2">
        <label className="flex min-w-[180px] flex-1 items-center gap-2 rounded-lg border border-app-border bg-app-bg px-3"><Search size={17} className="text-app-muted"/><input className="w-full bg-transparent py-2 text-sm outline-none" placeholder="Search questions or sample ID" value={search} onChange={e => { setSearch(e.target.value); setSelected(''); setZoom(false) }}/></label>
        <select aria-label="Response result" className={control} value={outcome} onChange={e => { setOutcome(e.target.value); setSelected(''); setZoom(false) }}><option value="all">All responses</option><option value="incorrect">Incorrect only</option><option value="correct">Correct only</option></select>
        <button className={control} onClick={() => setAdvanced(!advanced)} aria-expanded={advanced}><span className="flex items-center gap-2"><SlidersHorizontal size={16}/> Filters</span></button>
      </div>
      {advanced && <div className="mt-3 flex flex-wrap gap-2">
        <select aria-label="Model" className={control} value={model} onChange={e => { setModel(e.target.value); setSelected(''); setZoom(false) }}><option value="">All models</option>{data?.models.map(m => <option key={m.id} value={m.id}>{m.name}</option>)}</select>
        {filterSelect(difficulty, setDifficulty, options('difficulty'), 'All difficulties')}
        {filterSelect(visual, setVisual, options('visual_type'), 'All visual types')}
        {filterSelect(category, setCategory, options('category'), 'All categories')}
        <button className="px-3 text-sm text-app-accent" onClick={() => { setModel(''); setDifficulty(''); setVisual(''); setCategory(''); setOutcome('all'); setSearch(''); setSelected(''); setZoom(false) }}>Reset filters</button>
      </div>}
      <p className="mt-3 text-xs text-app-muted">{tasks.length} of {all.length} tasks · {data && !error ? 'Recorded predictions' : 'Offline / loading'}</p>
    </div>
    {task ? <>
      <div className="flex items-center justify-between gap-2">
        <button className={`${control} disabled:opacity-40`} disabled={index === 0} onClick={() => changeTask(index - 1)}><span className="flex items-center gap-1"><ChevronLeft size={16}/> Previous</span></button>
        <span className="text-sm text-app-muted">Task {index + 1} / {tasks.length}</span>
        <button className={`${control} disabled:opacity-40`} disabled={index === tasks.length - 1} onClick={() => changeTask(index + 1)}><span className="flex items-center gap-1">Next <ChevronRight size={16}/></span></button>
      </div>
      <div className="grid items-start gap-4 xl:grid-cols-2">
        <section className={panel}>
          <div className="mb-3 flex flex-wrap gap-2 text-xs capitalize text-app-muted">{[task.difficulty, task.category, task.visual_type, task.domain].filter(Boolean).map((v,i) => <span key={i} className="rounded border border-app-border px-2 py-1">{label(v!)}</span>)}</div>
          {task.image_url ? <button className="block w-full rounded-lg bg-white" onClick={() => setZoom(!zoom)} aria-label={zoom ? 'Shrink image' : 'Enlarge image'}><img src={task.image_url} alt="Benchmark visual" className={`mx-auto w-full object-contain ${zoom ? '' : 'max-h-[420px]'}`}/></button> : <div className="flex min-h-40 flex-col items-center justify-center gap-2 text-app-muted"><ImageOff/> Verified image unavailable</div>}
          <p className="mt-5 text-xs text-app-muted">QUESTION</p><h2 className="mt-1 text-lg font-medium">{task.question}</h2>
          <div className="mt-4 border-t border-app-border pt-4"><p className="text-xs text-app-muted">Independently verified answer</p><p className="mt-1 text-xl font-semibold text-app-success">{display(task.answer)} <span className="text-sm">{task.answer_unit ?? ''}</span></p></div>
          <details className="mt-4 text-xs text-app-muted"><summary className="cursor-pointer">Task metadata</summary><pre className="mt-2 whitespace-pre-wrap break-all">{JSON.stringify({ sample_id: task.sample_id, image_sha256: task.image_sha256, dataset_fingerprint: task.dataset_fingerprint },null,2)}</pre></details>
        </section>
        <section className={panel}>
          <h2 className="mb-1 font-semibold">Model responses</h2><p className="mb-4 text-xs text-app-muted">Select a response to inspect scoring details.</p>
          {data?.models.filter(m => !model || m.id === model).map(m => {
            const r = task.responses.find(r => r.model_id === m.id)
            if (outcome !== 'all' && (!r || !matches(r))) return null
            return <div key={m.id} className="border-b border-app-border py-3 last:border-0">
              <div className="flex items-center gap-2"><span className="h-2 w-2 rounded-full" style={{backgroundColor:m.color}}/><span className="flex-1 text-sm font-medium">{m.name}</span>{r?.correct === true ? <CheckCircle2 size={17} className="text-app-success"/> : r?.correct === false ? <XCircle size={17} className="text-app-danger"/> : <span className="text-xs text-app-muted">{r ? 'Unscored' : 'Not evaluated'}</span>}</div>
              {r && <><p className="mt-2 whitespace-pre-wrap break-words text-sm">{display(r.parsed_answer ?? r.raw_response)}</p><p className="mt-1 text-xs text-app-muted">{r.correct === true ? 'Correct' : r.correct === false ? 'Incorrect' : 'Unscored'}{typeof r.latency_seconds === 'number' ? ` · ${r.latency_seconds.toFixed(3)} s` : ''}</p><details className="mt-2 text-xs text-app-muted"><summary className="cursor-pointer text-app-accent">Response details</summary><p className="mt-2 font-medium">Raw response</p><pre className="mt-1 whitespace-pre-wrap break-words">{display(r.raw_response)}</pre><p className="mt-3 font-medium">Scoring and metadata</p><pre className="mt-1 whitespace-pre-wrap break-all">{JSON.stringify(Object.fromEntries(Object.entries(r).filter(([k]) => !['raw_response','name','color','model_id'].includes(k))),null,2)}</pre></details></>}
            </div>
          })}
        </section>
      </div>
    </> : data && <p className={`${panel} text-sm text-app-muted`}>No tasks match these filters.</p>}
  </div>
}
