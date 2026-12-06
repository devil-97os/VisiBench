import { useEffect, useState } from 'react'

export type Task = {has_question_image?:boolean; sample_id:string; image_id:string; question:string; display_answer:string; answer_unit:string|null; visual_type:string; question_difficulty:string; question_category:string; semantic_domain:string; template_id:string; image_sha256:string}
export type Choice = {source:string; sample:string}
export type Job = {id:string; status:string; stage:string; images?:number; questions?:number; requested?:number; settings?:{name:string; count:number}; results?:Prediction[]}
export type Prediction = {key:string; reference_type?:string; reference?:string; raw_response?:string; latency_seconds?:number; scoring?:{correct:boolean; status:string; reason:string}; error?:string}
export type Model = {key:string; label:string; available:boolean; reason:string; revision?:string; requests_24h?:number; limits?:number[]}
export type Options = {domains:string[]; styles:string[]; categories:string[]; resolutions:string[]; generator_versions:string[]}
export function pretty(s:string){return s.replaceAll('_',' ').replace(/^./,c=>c.toUpperCase())}
export async function api<T>(path:string,body?:unknown):Promise<T>{
 const res=await fetch('/api/studio/'+path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-Visibench':'studio'},body:JSON.stringify(body)})
 if(!res.ok){const data=await res.json().catch(()=>({}));throw Error(typeof data.detail==='string'?data.detail:data.detail?.[0]?.msg||'Request failed')}
 return res.json()
}
export function useData<T>(path:string,refresh=0){
 const [data,set]=useState<T>(); const [error,fail]=useState('')
 useEffect(()=>{let active=true;set(undefined);fail('');if(path)api<T>(path).then(v=>active&&set(v)).catch(e=>active&&fail(e.message));return()=>{active=false}},[path,refresh])
 return {data,error}
}
export function useJob(kind:string,id:string){
 const [job,set]=useState<Job>();const [error,fail]=useState('')
 useEffect(()=>{let active=true;let timer:ReturnType<typeof setTimeout>;set(undefined);fail('')
 async function poll(){try{const r=await api<Job>(kind+'/'+id);if(active){set(r);if(['queued','running'].includes(r.status))timer=setTimeout(poll,850)}}catch(e){if(active)fail(String(e))}}
 if(id)void poll();return()=>{active=false;clearTimeout(timer)}},[kind,id])
 return {job,error}
}
export const imageUrl=(source:string,sid:string)=>'/api/studio/tasks/'+source+'/'+sid+'/image'

