import { useEffect,useState } from 'react'
import { FlaskConical, SlidersHorizontal } from 'lucide-react'
import { api,pretty,imageUrl,useData,useJob,type Choice,type Job,type Task,type Model } from './studioClient'

export default function Playground({initial}:{initial?:Choice}){
 const [source,src]=useState(initial?.source||'diagnostic'),[sid,pick]=useState(initial?.sample||''),[upload,fileId]=useState('')
 const [questionPreview,preview]=useState(false)
 const [custom,edit]=useState(false),[question,ask]=useState(''),[reference,ref]=useState('')
 const [models,select]=useState<string[]>([]),[free,confirm]=useState(false),[options,opts]=useState<Record<string,string>>({})
 const [id,runId]=useState(''),[gen,setGen]=useState(''),[error,fail]=useState(''),[sending,send]=useState(false)
 const generated=useJob('datasets',gen),result=useJob('runs',id)
 const catalog=useData<Model[]>('models'), datasets=useData<Job[]>('datasets',Number(generated.job?.status==='completed'))
 const rows=useData<Task[]>(source!=='upload'?'tasks/'+source:'')
 const task=rows.data?.find(t=>t.sample_id===sid)||rows.data?.[0]
 const cloud=models.some(k=>k==='gemini'||k==='groq'),onlyOllama=models.length===1&&models[0]==='ollama'
 const busy=sending||['running','queued'].includes(result.job?.status||'')
 useEffect(()=>{if(generated.job?.status==='completed'){src(generated.job.id);pick('');edit(false);runId('')}},[generated.job])
 async function generate(){send(true);fail('');try{const r=await api<Job>('datasets',{count:1,per_image:3,difficulty:'balanced',name:'Playground task'});setGen(r.id)}catch(e){fail(String(e))}finally{send(false)}}
 async function uploadImage(file?:File){if(!file)return;fileId('');fail('');try{const r=await fetch('/api/studio/uploads',{method:'POST',headers:{'X-Visibench':'studio'},body:file});const d=await r.json();if(!r.ok)throw Error(d.detail);fileId(d.id)}catch(e){fail(String(e))}}
 async function evaluate(){fail('');send(true);try{
 const params=Object.fromEntries(Object.entries(options).filter(([k,v])=>v!==''&&!cloud&&(onlyOllama||k==='max_tokens')).map(([k,v])=>[k,Number(v)]))
 const c={models,options:params,free_only:cloud&&free,...(source==='upload'?{upload}:{source,sample:task?.sample_id}),...((custom||source==='upload')?{question,reference}: {})}
 const r=await api<Job>('runs',c);runId(r.id)}catch(e){fail(String(e))}finally{send(false)}}
 const picture=source==='upload'?(upload?'/api/studio/uploads/'+upload+'/image':''):task?imageUrl(source,task.sample_id)+(questionPreview&&!custom&&task.has_question_image?'?variant=question':''):''
 const changeSource=(v:string)=>{src(v);pick('');edit(false);ask('');ref('');runId('')}
 const modelChoice=(m:Model)=><label className={'model-choice '+m.key} key={m.key}><input type="checkbox" disabled={!m.available||busy||((m.key==='gemini'||m.key==='groq')&&!free)} checked={models.includes(m.key)} onChange={()=>{select(ms=>ms.includes(m.key)?ms.filter(k=>k!==m.key):[...ms,m.key]);runId('')}}/><span>{m.label}<small>{free&&m.reason.startsWith('Confirm free plan')?'Free-only plan confirmed for this request':m.reason}{m.limits&&` · ${m.requests_24h}/${m.limits[2]} requests in 24h`}</small></span></label>
 return <section className="studio"><div className="play-layout"><div className="stimulus">
 <div className="studio-heading"><h2>Visual task</h2><button disabled={busy||['running','queued'].includes(generated.job?.status||'')} onClick={generate}>Generate a task</button></div>
 {generated.job&&generated.job.status!=='completed'&&<p role="status">{generated.job.stage}</p>}
 <label>Image source<select value={source} onChange={e=>changeSource(e.target.value)}><option value="diagnostic">Diagnostic library</option><option value="upload">Upload an image</option>{datasets.data?.filter(d=>d.status==='completed').map(d=><option key={d.id} value={d.id}>{d.settings?.name} · {d.id.slice(0,6)}</option>)}</select></label>
 {source==='upload'?<label>PNG, JPEG or WebP · up to 6 MiB<input type="file" accept="image/png,image/jpeg,image/webp" onChange={e=>{runId('');void uploadImage(e.target.files?.[0])}}/></label>:<label>Verified task<select value={task?.sample_id||''} onChange={e=>{pick(e.target.value);edit(false);runId('')}}>{rows.data?.map(t=><option key={t.sample_id} value={t.sample_id}>{pretty(t.visual_type)} · {t.question}</option>)}</select></label>}
 {source!=='upload'&&!custom&&task?.has_question_image&&<label className="check"><input type="checkbox" checked={questionPreview} onChange={e=>preview(e.target.checked)}/>Preview question on image</label>}
 {picture&&<img className="play-image" src={picture} alt={task?.semantic_domain||'Uploaded visual task'}/>}
 {source!=='upload'&&task&&<details><summary>Other questions for this image</summary>{rows.data?.filter(t=>t.image_id===task.image_id).map(t=><button className="text-option" key={t.sample_id} onClick={()=>{pick(t.sample_id);edit(false);runId('')}}>{t.question}</button>)}</details>}
 </div><div className="play-controls"><h2>Evaluation</h2>{source!=='upload'&&<label className="check"><input type="checkbox" checked={custom} onChange={e=>{edit(e.target.checked);ask('');runId('')}}/>Write a custom question</label>}
 {custom||source==='upload'?<><label>Your question<textarea maxLength={1500} value={question} onChange={e=>{ask(e.target.value);runId('')}}/></label><label>User-provided reference (optional)<input value={reference} maxLength={256} onChange={e=>{ref(e.target.value);runId('')}}/></label><small>Exact matches to verified tasks and supported table cell lookups can be independently scored. Other references are user-provided.</small></>:task&&<><h3>{task.question}</h3><details><summary>Verified reference answer</summary><p>{task.display_answer} {task.answer_unit}</p></details></>}
 <h3>Compare models</h3><label className="check"><input type="checkbox" checked={free} disabled={busy} onChange={e=>{confirm(e.target.checked);if(!e.target.checked)select(ms=>ms.filter(k=>k!=='gemini'&&k!=='groq'))}}/>I verified that both provider accounts I intend to use are free-only. Enable cloud selection.</label>
 <small>Check the Gemini project billing tier or Groq organization plan first. Run evaluation sends the image and question to the selected providers.</small>
 {catalog.data?.filter(m=>!m.key.startsWith('adapt:')).map(modelChoice)}
 <details><summary>Experimental SmolVLM adapters</summary>{catalog.data?.filter(m=>m.key.startsWith('adapt:')).map(modelChoice)}</details>
 <details><summary><SlidersHorizontal size={15}/> Inference settings</summary>{cloud?<p>Cloud comparison uses the fixed benchmark settings, including temperature 0 and a 128-token output limit.</p>:<div className="fields">{(onlyOllama?['max_tokens','temperature','top_p','seed','context']:['max_tokens']).map((k,i)=><label key={k}>{['Maximum output tokens','Temperature','Top-p','Seed','Context length'][i]}<input type="number" step={['temperature','top_p'].includes(k)?0.1:1} placeholder={['24','0','Model default','42','4096'][i]} value={options[k]||''} onChange={e=>opts({...options,[k]:e.target.value})}/></label>)}</div>}</details>
 <button className="primary" disabled={busy||!models.length||models.some(k=>!catalog.data?.find(m=>m.key===k)?.available)||!picture||(cloud&&!free)||((custom||source==='upload')&&!question.trim())} onClick={evaluate}><FlaskConical size={16}/> Run evaluation</button>
 </div></div>{(error||rows.error||catalog.error||result.error||datasets.error||generated.error)&&<p role="alert">{error||rows.error||catalog.error||result.error||datasets.error||generated.error}</p>}
 {result.job&&<section aria-live="polite"><div className="studio-heading"><h2>Model responses</h2><small>{result.job.stage}</small></div>{result.job.results?.map(r=><article className="response" key={r.key}><div className="studio-heading"><strong>{catalog.data?.find(m=>m.key===r.key)?.label}</strong><span>{r.error?'Error':r.scoring?pretty(r.scoring.status):'Unscored'} {r.latency_seconds!=null&&` · ${r.latency_seconds.toFixed(2)} s`}</span></div><p>{r.error||r.raw_response||'(Empty response)'}</p><small>{r.reference_type} {r.reference_type==='user-provided'?r.reference:''}</small><details><summary>Prediction details</summary><pre>{JSON.stringify(r,null,2)}</pre></details></article>)}</section>}
 </section>
}

