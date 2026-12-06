import {setTimeout as sleep} from 'node:timers/promises';


const origin="http://127.0.0.1:8080";
const tab=await (await fetch("http://127.0.0.1:9326/json/new?"+encodeURIComponent(origin),{method:"PUT"})).json();
const ws=new WebSocket(tab.webSocketDebuggerUrl);
await new Promise(r=>ws.onopen=r);
let id=0;
const pending=new Map();
ws.onmessage=e=>{const m=JSON.parse(e.data);pending.get(m.id)?.(m);pending.delete(m.id);};
function send(method,params){const n=++id;return new Promise(r=>{pending.set(n,r);ws.send(JSON.stringify({id:n,method,params}));});}
async function js(expression){const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.result?.exceptionDetails)throw Error(JSON.stringify(r.result.exceptionDetails));return r.result?.result.value;}
async function until(expr){for(let i=0;i<90;i++){const x=await js(expr);if(x)return x;await sleep(500);}throw Error('Timed out: '+expr+' '+await js('document.body.innerText.slice(-850)'));}
async function click(label){
 const find="Array.from(document.querySelectorAll('button')).find(b=>b.innerText.trim()==="+JSON.stringify(label)+" && !b.disabled)";
 await until("!!"+find);await js(find+".click()");
}
try{
await send('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false}); await until("!!document.querySelector('h1')"); 
for(const name of ['Overview','Experiments','Capability Analysis','VisiBench Adapt','Settings','AI Playground','Dataset Factory']){
 await click(name);await sleep(1500);
 console.log(JSON.stringify({page:name,heading:await js("document.querySelector('h1').innerText"),text:await js("document.querySelector('main').innerText.slice(0,1300)")}));
}
const oldZip=await js("document.querySelector('.exports a')?.href");
await click('Generate dataset');
await until("!!document.querySelector('.exports a') && document.querySelector('.exports a').href!=="+JSON.stringify(oldZip||''));
await until("document.querySelector('.task-grid img')?.naturalWidth>0");
const zip=await js("document.querySelector('.exports a').href");
const response=await fetch(zip);const bytes=Buffer.from(await response.arrayBuffer());
if(response.status!==200||bytes.readUInt16LE(0)!==0x4b50)throw Error('ZIP export failed');
console.log(JSON.stringify({zip,bytes:bytes.length,task:await js("document.querySelector('.task-grid article').innerText")}));
} finally {ws.close();}
