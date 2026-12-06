// Windows local end-to-end test. Edge runs headless with a temporary profile.
import { spawn } from 'node:child_process'
import { mkdtemp, readFile, writeFile, mkdir } from 'node:fs/promises'
import os from 'node:os'
import path from 'node:path'
const snapshot=process.argv.includes('--screenshots')
const research=snapshot||process.argv.includes('--research')
const submission=process.argv.includes('--submission')
const evidence=path.resolve(submission?'submission/demo/frames':research?'adaptation/demo':'interactive/demo')
await mkdir(evidence,{recursive:true})
const profile=await mkdtemp(path.join(os.tmpdir(),'visibench-edge-'))
const edge=spawn(process.env.EDGE_PATH||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',['--headless=new','--disable-gpu','--no-first-run','--disable-extensions','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'],{windowsHide:true,stdio:'ignore'})
const sleep=ms=>new Promise(r=>setTimeout(r,ms))
async function until(fn,n=120){for(let i=0;i<n;i++){let value;try{value=await fn()}catch{}if(value)return value;await sleep(1000)}throw Error('Timed out: '+fn)}
try{
 const port=await until(async()=>(await readFile(path.join(profile,'DevToolsActivePort'),'utf8')).split('\n')[0])
 const tabs=await (await fetch('http://127.0.0.1:'+port+'/json/list')).json()
 const ws=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl)
 await new Promise(r=>ws.onopen=r)
 let seq=0;const pending=new Map()
 ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id)pending.get(m.id)?.(m)}
 async function cmd(method,params={}){const id=++seq;const promise=new Promise(r=>pending.set(id,r));ws.send(JSON.stringify({id,method,params}));const msg=await promise;pending.delete(id);if(msg.error)throw Error(msg.error.message);return msg.result}
 async function js(expression){const r=await cmd('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.text);return r.result.value}
 async function click(text){return js("Array.from(document.querySelectorAll('button')).find(b=>b.textContent.trim()==="+JSON.stringify(text)+")?.click()")}
 async function shot(name){await js('window.scrollTo(0,0)');const {data}=await cmd('Page.captureScreenshot',{format:'png',captureBeyondViewport:true});await writeFile(path.join(evidence,name+'.png'),Buffer.from(data,'base64'))}
 await cmd('Emulation.setDeviceMetricsOverride',{width:1450,height:1200,deviceScaleFactor:1,mobile:false})
 await cmd('Page.navigate',{url:'http://127.0.0.1:5173'})
 await until(()=>js("document.body.innerText.includes('Dataset Factory')"))
 if(submission){await (await import("./submission_browser.mjs")).walk({cmd,js,click,shot,until,sleep,evidence})}else if(research){
   await click('Capability Analysis')
   await until(()=>js("document.body.innerText.includes('Training focus')"))
   await shot('capability')
   if(!snapshot){
   await click('Generate targeted study')
   await until(()=>js("document.body.innerText.includes('Frozen study')"),360)
   const selectScript="(()=>{const e=document.querySelectorAll('.studio-form select')[2]; e.value='demo'; e.dispatchEvent(new Event('change',{bubbles:true}))})()"
   await js(selectScript)
   await click('Start training')
   await until(()=>js("document.querySelector('.monitor')?.innerText.includes('completed')"),180)
   await shot('live-demo')
   await js("(()=>{const e=document.querySelector('.studio-form select');e.value='pilot01';e.dispatchEvent(new Event('change',{bubbles:true}))})()")
   }else{await click('VisiBench Adapt')}
   await until(()=>js("document.body.innerText.includes('paired p')"))
   await shot('adapt')
   console.log(await js("document.querySelector('.research').innerText"))
 }else{
 await click('Dataset Factory')
 await until(()=>js("!!document.querySelector('.studio-form')"))
 async function change(label,val){await js(`(()=>{const e=Array.from(document.querySelectorAll('.studio label')).find(l=>l.firstChild.textContent.trim()===${JSON.stringify(label)})?.querySelector('select,input');if(!e)throw Error('field');Object.getOwnPropertyDescriptor(Object.getPrototypeOf(e),'value').set.call(e,${JSON.stringify(val)});e.dispatchEvent(new Event(e.tagName==='SELECT'?'change':'input',{bubbles:true}));})()`)}
 await change('Visual type','bar');await change('Question difficulty','easy');await change('Number of images','1')
 await js("document.querySelector('.studio-form details').open=true")
 await change('Visual complexity','easy');await change('Dataset name','Browser demonstration');await change('Random seed','14626')
 await js("document.querySelector('.studio-form details').open=false")
 await click('Generate dataset')
 await until(()=>js("document.querySelector('select[aria-label=\"View dataset\"]')?.selectedOptions[0]?.textContent.includes('Browser demonstration') && document.querySelector('.task-grid article img')?.complete"))
 await shot('factory')
 await click('Open in Playground')
 await until(()=>js("document.querySelector('.play-image')?.complete && !Array.from(document.querySelectorAll('button')).find(b=>b.textContent.includes('Run evaluation'))?.disabled"))
 await click('Run evaluation')
 await until(()=>js("document.querySelector('.response details') && document.querySelector('.response .studio-heading span')?.textContent.includes(' s')"),240)
 await shot('playground');console.log(await js("document.querySelector('.response').innerText"))
 }
 await cmd('Browser.close')
}finally{edge.kill()}

