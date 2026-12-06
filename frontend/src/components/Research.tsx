import { useEffect, useState } from 'react'
import { api, useData, pretty } from './studioClient'
import './studio.css'
import './research.css'

type Metric={n:number;correct:number;accuracy:number;lower:number;upper:number;median_seconds:number|null}
type Groups=Record<string,Record<string,Metric>>
type Analysis={overall:Metric;scheduled:number;groups:Groups;ranked:string[];outcomes:Record<string,number>;failures:{sample_id:string;question:string;reason:string}[]}
const percent=(x:number)=>Number((100*x).toFixed(1))+'%'
const tally=(m:Metric)=>m.correct+' / '+m.n+' · '+percent(m.accuracy)
function Metrics({groups}:{groups:Record<string,Metric>}){
 return <table><thead><tr><th>Group</th><th>Correct / observed</th><th>95% Wilson interval</th><th>Median latency</th></tr></thead><tbody>{Object.entries(groups).map(([key,m])=><tr key={key}><td>{pretty(key)}</td><td>{tally(m)}</td><td>{percent(m.lower)}–{percent(m.upper)}</td><td>{m.median_seconds?.toFixed(2)} s</td></tr>)}</tbody></table>
}
export function Capability({open,adapt}:{open:(s:string)=>void;adapt:(s:string)=>void}){
 const [model,setModel]=useState('SmolVLM base'),[axis,setAxis]=useState('question_category'),[focus,choose]=useState<string[]>([]),[busy,setBusy]=useState(false),[issue,fail]=useState('')
 const runtime=useData<{design:boolean;reason:string}>('research/runtime').data
 const models=useData<string[]>('research/models'),{data:d,error}=useData<Analysis>('research/capabilities?model='+encodeURIComponent(model))
 const [target,T]=useState(60),[challenge,C]=useState(15)
 useEffect(()=>choose(d?.ranked.slice(0,2)??[]),[d])
 async function generate(){setBusy(true);fail('');try{const r=await api<{id:string}>('research/designs',{focus,targeted:target,challenge});adapt(r.id)}catch(e){fail(String(e))}finally{setBusy(false)}}
 const types=d?Object.keys(d.groups.visual_type):[], cats=d?Object.keys(d.groups.question_category):[]
 const strengths=d?[...d.ranked].sort((a,b)=>d.groups.question_category[b].lower-d.groups.question_category[a].lower):[]
 return <section className="studio research"><label className="model-field">Diagnostic model<select value={model} onChange={e=>setModel(e.target.value)}>{(models.data??[model]).map(k=><option key={k}>{k}</option>)}</select></label>
 {(error||issue||models.error)&&<p role="alert">{error||issue||models.error}</p>}
 {d?<><div className="research-summary"><div><small>Diagnostic accuracy</small><strong>{tally(d.overall)}</strong><small>{d.overall.n} of {d.scheduled} scheduled predictions</small></div>{[[strengths[0],'Strongest observed'],[d.ranked[0],'Lowest supported']].map(([key,label])=>key&&<div key={label}><small>{label}</small><strong>{pretty(key)}</strong><small>{tally(d.groups.question_category[key])}</small></div>)}</div>
 <h2>Capability heatmap</h2><div className="research-scroll"><table><thead><tr><th>Visual type</th>{cats.map(c=><th key={c}>{pretty(c)}</th>)}</tr></thead><tbody>{types.map(t=><tr key={t}><th>{pretty(t)}</th>{cats.map(c=>{const m=d.groups.heatmap[t+' / '+c];return <td key={c} style={m?{backgroundColor:'rgba(238,151,180,'+(.05+m.accuracy*.27)+')'}:{}}>{m?tally(m):'—'}</td>})}</tr>)}</tbody></table></div>
 <h2>Training focus</h2><p>Categories with at least eight observations are ranked by their upper accuracy bound. Overlapping intervals can leave the ranking uncertain.</p>
 {model==='SmolVLM base'?<><div className="actions">{d.ranked.map(c=><label className="check" key={c}><input type="checkbox" checked={focus.includes(c)} onChange={e=>choose(e.target.checked?[...focus,c]:focus.filter(x=>x!==c))}/>{pretty(c)}</label>)}</div>
 <details><summary>Training mixture</summary><div className="fields"><label>Targeted %<input type="number" min="10" max="75" value={target} onChange={e=>T(+e.target.value)}/></label><label>Challenge %<input type="number" min="0" max="25" value={challenge} onChange={e=>C(+e.target.value)}/></label><span>General retention {100-target-challenge}%</span></div></details>
 <button className="primary" disabled={!runtime?.design||busy||!focus.length||focus.length>3} onClick={generate}>Generate targeted study</button>{runtime&&!runtime.design&&<p>{runtime.reason}</p>}</>:<p>Suggested focus · {d.ranked.slice(0,2).map(pretty).join(', ')}. Local training is available for SmolVLM base.</p>}
 <details><summary>Statistical breakdowns and response outcomes</summary><select aria-label="Breakdown" value={axis} onChange={e=>setAxis(e.target.value)}>{Object.keys(d.groups).map(k=><option value={k} key={k}>{pretty(k)}</option>)}</select><Metrics groups={d.groups[axis]}/><p>{Object.entries(d.outcomes).map(([k,v])=>pretty(k)+' '+v).join(' · ')}</p></details>
 <details><summary>Inspect {d.failures.length} unsuccessful predictions</summary>{d.failures.map(r=><p key={r.sample_id}><button onClick={()=>open(r.sample_id)}>{r.question}</button> <small>{r.reason}</small></p>)}</details></>:!error&&<p>Loading recorded predictions…</p>}</section>
}

type History={step:number;loss:number;epoch:number;elapsed_seconds:number;reserved:number}
type Run={id:string;arm:string;state:string;steps:number;error?:string;history:History[];config?:{trainable_params:number;total_params:number};verification?:{validation_example_mean_loss:number;peak_reserved:number}}
type Comparison={models:Record<string,{overall:Metric;groups:Groups}>;pairs:Record<string,{change_pp:number;relative_percent:number|null;gained:number;lost:number;exact_mcnemar_p:number;n:number}>}
type Study={ready:boolean;stage:string;protocol?:{focus:string[];sets:Record<string,{count:number}>};runs:Run[];comparison?:Comparison}
export function Adapt({initial}:{initial:string}){
 const runtime=useData<{training:boolean;reason:string}>('research/runtime').data
 const [id,pick]=useState(initial||'pilot01'),[study,set]=useState<Study>(),[ids,list]=useState<string[]>([]),[error,fail]=useState(''),[arm,A]=useState('targeted'),[preset,P]=useState('pilot'),[pending,wait]=useState(false),[notice,N]=useState('')
 useEffect(()=>{let live=true;async function refresh(){try{const all=await api<string[]>('research/studies');if(live)list(all);if(!all.includes(id))return;const d=await api<Study>('research/studies/'+id);if(live){set(d);fail('')}}catch(e){if(live)fail(String(e))}}
 set(undefined);N('');void refresh();const t=setInterval(refresh,2000);return()=>{live=false;clearInterval(t)}},[id])
 async function action(path:string,body:unknown){wait(true);try{await api('research/studies/'+id+'/'+path,body);N('Request accepted · progress updates automatically')}catch(e){N(String(e))}finally{wait(false)}}
 const [lr,setLr]=useState(0.0001),[seed,setSeed]=useState(731)
 const running=study?.runs.some(r=>r.state==='running')
 return <section className="studio research"><div className="studio-form"><div className="fields"><label>Base model<input readOnly value="SmolVLM-500M-Instruct"/></label><label>Dataset study<select value={id} onChange={e=>pick(e.target.value)}>{[...new Set([id,...ids])].map(k=><option key={k}>{k}</option>)}</select></label><label>Training objective<select value={arm} onChange={e=>A(e.target.value)}><option value="targeted">Target observed weaknesses</option><option value="general">Balanced general control</option></select></label><label>Training preset<select value={preset} onChange={e=>P(e.target.value)}><option value="pilot">Controlled pilot · 5 steps</option><option value="demo">Live demonstration · 1 step</option></select></label></div>
 <details><summary>Optimization settings</summary><div className="fields"><label>Learning rate<input type="number" min="0.00001" max="0.0003" step="0.00001" value={lr} onChange={e=>setLr(+e.target.value)}/></label><label>Optimizer seed<input type="number" min="0" value={seed} onChange={e=>setSeed(+e.target.value)}/></label></div><p>AdamW · LoRA rank 8, alpha 16, dropout 0.05 · batch 1, accumulation 4 · language attention query and value projections.</p></details>
 <button className="primary" disabled={!runtime?.training||pending||running||!study?.ready||lr<1e-5||lr>3e-4||!Number.isInteger(seed)||seed<0||seed>=2**31} onClick={()=>action('train',{arm,preset,lr,seed})}>Start training</button>{runtime&&!runtime.training&&<p>{runtime.reason}</p>}</div>
 {error&&<p role="alert">{error}</p>}{notice&&<p role="status">{notice}</p>}
 {study?.ready?<p>Frozen study · {Object.entries(study.protocol!.sets).map(([k,v])=>v.count+' '+k).join(' / ')}. Target focus: {study.protocol!.focus.map(pretty).join(', ')}.</p>:<p>{study?.stage==='failed'?'Dataset preparation failed. Inspect the study error report.':!study?'Select a prepared study to see training progress.':'Preparing independently verified datasets…'}</p>}
 <h2>Training monitor</h2>{!study?.runs.length&&<p>Training history will appear after a job starts.</p>}
 {study?.runs.map(r=>{const last=r.history.at(-1);return <article className="monitor" key={r.id}><div className="studio-heading"><h3>{pretty(r.id)}</h3><span>{r.state}</span></div><progress value={last?.step??0} max={r.steps??5}/><p>{last?'Step '+last.step+' / '+r.steps+' · epoch '+last.epoch.toFixed(2)+' · loss '+last.loss.toFixed(3)+' · '+last.elapsed_seconds.toFixed(1)+' s':'Waiting for first optimizer update'}</p>{r.config&&<small>{r.config.trainable_params.toLocaleString()} trainable / {r.config.total_params.toLocaleString()} parameters</small>}{last&&<small> · {(last.reserved/2**30).toFixed(2)} GiB reserved</small>}{r.verification&&<p>Validation loss {r.verification.validation_example_mean_loss.toFixed(3)}</p>}{r.error&&<p role="alert">{r.error}</p>}{r.state==='running'&&<button onClick={()=>action('cancel/'+r.id,{})}>Cancel at next step</button>}</article>})}
 <h2>Held-out comparison</h2>{study?.comparison?<><Metrics groups={Object.fromEntries(Object.entries(study.comparison.models).map(([k,m])=>[k,m.overall]))}/>{Object.entries(study.comparison.pairs).map(([k,p])=><p key={k}>{pretty(k)} · {p.change_pp.toFixed(2)} pp · {p.gained} gained, {p.lost} lost · paired p = {p.exact_mcnemar_p.toFixed(3)} · relative {p.relative_percent?.toFixed(1)??'undefined'}%</p>)}<details><summary>Accuracy by capability and difficulty</summary>{Object.entries(study.comparison.models).map(([name,m])=><div key={name}><h3>{pretty(name)}</h3>{Object.entries(m.groups).map(([key,values])=><div key={key}><h4>{pretty(key)}</h4><Metrics groups={values}/></div>)}</div>)}</details></>:<button disabled={pending||!['general','targeted'].every(a=>study?.runs.some(r=>r.id===a&&r.state==='completed'))} onClick={()=>action('compare',{})}>Evaluate all three models</button>}</section>
}

