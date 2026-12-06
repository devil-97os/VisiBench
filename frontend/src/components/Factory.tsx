import {useEffect,useState} from 'react'
import {ArrowUpRight,Download,SlidersHorizontal} from 'lucide-react'
import {api,imageUrl,pretty,useData,useJob,type Job,type Options,type Task,type Choice} from './studioClient'
import './studio.css'

export function Select({label,value,items,onChange}:{label:string;value:string;items:string[];onChange:(s:string)=>void}){
 return <label>{label}<select value={value} onChange={e=>onChange(e.target.value)}>{items.map(i=><option key={i} value={i}>{pretty(i)}</option>)}</select></label>
}
export default function Factory({open}:{open:(choice:Choice)=>void}){
 const [fields,set]=useState<Record<string,string>>({visual:'mixed',difficulty:'balanced',count:'4',per_image:'2',domain:'mixed',style:'random',complexity:'mixed',category:'any',preset:'balanced',version:'2.0',resolution:'1024x768',seed:'',name:'Generated dataset'})
 const [options,opt]=useState<Options>();const [error,fail]=useState('');const [id,choose]=useState('');const [page,turn]=useState(0)
 const [sending,send]=useState(false);const {job,error:pollError}=useJob('datasets',id)
 const history=useData<Job[]>('datasets',Number(job?.status==='completed'))
 const gallery=useData<Task[]>(job?.status==='completed'?'tasks/'+id:'')
 useEffect(()=>{fetch('/api/dataset/generation-options').then(r=>r.json()).then(opt).catch(()=>fail('Generation settings unavailable'))},[])
 useEffect(()=>{if(!id&&history.data?.length)choose(history.data[0].id)},[history.data,id])
 const field=(k:string,v:string)=>set(s=>({...s,[k]:v}))
 const select=(k:string,label:string,items:string[])=><Select label={label} value={fields[k]} items={items} onChange={v=>field(k,v)}/>
 async function generate(){fail('');send(true);try{const c={...fields,count:Number(fields.count),per_image:Number(fields.per_image),seed:fields.seed?Number(fields.seed):undefined,preset:fields.version==='2.0'&&fields.difficulty==='balanced'?fields.preset:'balanced'};const r=await api<Job>('datasets',c);turn(0);choose(r.id)}catch(e){fail(String(e))}finally{send(false)}}
 const busy=sending||['running','queued'].includes(job?.status||'')
 return <section className="studio"><form className="studio-form" onSubmit={e=>{e.preventDefault();void generate()}}><div className="fields">
 {select('visual','Visual type',['mixed','bar','line','pie','table'])}{select('difficulty','Question difficulty',['balanced','easy','medium','hard'])}
 {(['count','per_image'] as const).map((k,i)=><label key={k}>{i?'Questions per image':'Number of images'}<input required type="number" min="1" max={i?6:32} value={fields[k]} onChange={e=>field(k,e.target.value)}/></label>)}</div>
 <details><summary><SlidersHorizontal size={15}/> Advanced settings</summary><div className="fields">
 {select('domain','Semantic domain',['mixed',...(options?.domains||[])])}{select('style','Visual style',['random',...(options?.styles||[])])}
 {select('complexity','Visual complexity',['mixed','easy','medium','hard'])}{select('category','Question category',['any',...(options?.categories||[])])}
 {select('version','Generator version',options?.generator_versions||['2.0'])}{fields.version==='2.0'&&fields.difficulty==='balanced'&&select('preset','Difficulty distribution',['balanced','beginner','advanced'])}
 {select('resolution','Resolution',options?.resolutions||['1024x768'])}<label>Random seed<input placeholder="Automatic" type="number" min="0" max="4294967295" value={fields.seed} onChange={e=>field('seed',e.target.value)}/></label>
 <label>Dataset name<input maxLength={64} required value={fields.name} onChange={e=>field('name',e.target.value)}/></label></div></details>
 <div className="actions"><button className="primary" disabled={busy||!options}>Generate dataset</button>{busy&&job&&<button type="button" onClick={()=>api('datasets/'+id+'/cancel',{}).catch(e=>fail(e.message))}>Cancel</button>}
 <span role="status">{job&&`${job.stage} · ${job.images||0} images`}{job?.status==='completed'&&` · ${job.questions}/${job.requested} verified questions`}</span></div></form>
 {(error||pollError||gallery.error||history.error)&&<p role="alert">{error||pollError||gallery.error||history.error}</p>}
 <div className="studio-heading"><h2>Generated datasets</h2><select aria-label="View dataset" value={id} onChange={e=>{choose(e.target.value);turn(0)}}>{id&&!history.data?.some(r=>r.id===id)&&<option value={id}>{job?.settings?.name||'Current job'}</option>}{history.data?.map(r=><option key={r.id} value={r.id}>{r.settings?.name} · {r.id.slice(0,6)}</option>)}</select></div>
 {gallery.data?<><div className="exports"><Download size={16}/>{['zip','jsonl','csv','chat'].map(f=><a key={f} href={'/api/studio/datasets/'+id+'/export/'+f}>{f==='chat'?'Conversations':f.toUpperCase()}</a>)}</div>
 <div className="task-grid">{gallery.data.slice(page*4,page*4+4).map(t=><article key={t.sample_id}><img src={imageUrl(id,t.sample_id)+(t.has_question_image?"?variant=question":"")} alt={t.visual_type+' for '+t.semantic_domain}/><small>{pretty(t.question_difficulty)} · {pretty(t.question_category)}</small><h3>{t.question}</h3><p>Verified answer <strong>{t.display_answer} {t.answer_unit}</strong></p><details><summary>Task details</summary><code>{t.sample_id}<br/>{t.template_id}<br/>SHA-256 {t.image_sha256}</code></details><button onClick={()=>open({source:id,sample:t.sample_id})}>Open in Playground <ArrowUpRight size={15}/></button></article>)}</div>
 {gallery.data.length>4&&<div className="actions"><button disabled={!page} onClick={()=>turn(page-1)}>Previous</button><span>Page {page+1} of {Math.ceil(gallery.data.length/4)}</span><button disabled={(page+1)*4>=gallery.data.length} onClick={()=>turn(page+1)}>Next</button></div>}</>:<p className="quiet">{busy?'Your verified tasks will appear here when generation finishes.':job?.status==='failed'?job.stage:'Generate a dataset or select a completed job to inspect its tasks.'}</p>}
 </section>
}

