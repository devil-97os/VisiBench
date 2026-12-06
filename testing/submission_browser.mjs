// Capture genuine screens, then encode the recorded sequence with browser MediaRecorder.
import {readFile,writeFile} from 'node:fs/promises'
import path from 'node:path'
export async function walk({cmd,js,click,shot,until,sleep,evidence}){
 const frames=[], checks={}
 async function frame(name,caption){await shot(name);frames.push({name,caption})}
 const ready=expression=>until(()=>js(expression),90)
 await ready("document.body.innerText.includes('Model performance')")
 await frame('overview','Recorded diagnostic evaluations of numerical charts and tables')
 await click('Dataset Factory')
 await ready("document.querySelector('.studio-form button.primary')?.disabled===false")
 const previous=await js("document.querySelector('select[aria-label=\"View dataset\"]').value")
 await click('Generate dataset')
 await ready("document.querySelector('select[aria-label=\"View dataset\"]').value!=="+JSON.stringify(previous)+" && document.querySelector('.task-grid img')?.naturalWidth>0 && !!document.querySelector('.exports')")
 checks.factory=await js("document.querySelector('.studio-form [role=status]').innerText")
 checks.export=await js("fetch(document.querySelector('.exports a').href).then(async r=>[r.status,(await r.blob()).size])")
 await frame('factory','A fresh local generation job produced images and independently verified questions')
 await click('Open in Playground')
 await ready("document.querySelector('.play-image')?.naturalWidth>0 && !Array.from(document.querySelectorAll('button')).find(b=>b.textContent.includes('Run evaluation'))?.disabled")
 await click('Run evaluation')
 await ready("document.querySelector('.response details') && document.querySelector('.response .studio-heading span')?.textContent.includes(' s')")
 checks.live=await js("document.querySelector('.response').innerText")
 await frame('playground','Live local inference on a newly generated image; the scorer compares the raw answer')
 await click('Capability Analysis')
 await ready("document.body.innerText.includes('Training focus')")
 await frame('capabilities','Historical diagnostic support counts guide the proposed training mixture')
 await js("document.querySelectorAll('.research details')[2].open=true;document.querySelectorAll('.research details')[2].querySelector('button').click()")
 await ready("document.body.innerText.includes('Model responses') && document.querySelector('img')?.naturalWidth>0")
 await frame('explorer','An individual diagnostic question links to original predictions and scoring evidence')
 await js("const e=document.querySelector('input[placeholder*=Search]');Object.getOwnPropertyDescriptor(Object.getPrototypeOf(e),'value').set.call(e,'unmatched-ZZ-000000');e.dispatchEvent(new Event('input',{bubbles:true}))")
 checks.empty=await js("document.body.innerText.slice(-500)")
 await click('VisiBench Adapt')
 await ready("document.body.innerText.includes('paired p')")
 await frame('adapt','Recorded GPU training and held-out results: the five-update pilot tied the base model')
 await click('Settings')
 await ready("document.body.innerText.includes('Local workspace settings')")
 await click('Open AI Playground')
 await ready("!!document.querySelector('.play-controls')")
 await cmd('Emulation.setDeviceMetricsOverride',{width:393,height:852,deviceScaleFactor:1,mobile:true})
 await js("document.querySelector('[aria-label=\"Open navigation\"]').click()")
 await click('Overview')
 await ready("document.body.innerText.includes('Model performance')")
 checks.mobile=await js("({width:innerWidth,heading:document.querySelector('h1').innerText,scrollWidth:document.documentElement.scrollWidth})")
 await cmd('Network.enable')
 await cmd('Network.emulateNetworkConditions',{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0})
 await sleep(6000)
 checks.disconnect=await js("document.body.innerText.slice(0,1000)")
 await cmd('Network.emulateNetworkConditions',{offline:false,latency:0,downloadThroughput:-1,uploadThroughput:-1})
 await cmd('Emulation.setDeviceMetricsOverride',{width:1450,height:1000,deviceScaleFactor:1,mobile:false})
 const logs=JSON.parse(await readFile('submission/reproducibility/linux-v1/checks.json','utf8'))
 const txt=logs.map(r=>r.name.padEnd(28)+' exit '+r.exit+'   '+r.seconds.toFixed(2)+' s').join('\n')
 await cmd('Page.navigate',{url:'about:blank'})
 await js("document.body.style='padding:50px;background:#17141b;color:#fff;font:24px monospace';document.body.innerText="+JSON.stringify('VisiBench · Offline Linux container\n\nRecorded clean-run checks\n\n'+txt))
 await frame('container','Docker validation with networking disabled, including same-seed replay and rejection cases')
 await writeFile(path.join(evidence,'../browser-checks.json'),JSON.stringify(checks,null,2))
 const images=[]
 for(const f of frames){images.push({...f,url:'data:image/png;base64,'+(await readFile(path.join(evidence,f.name+'.png'))).toString('base64')})}
 const b64=await js(`(async items=>{
 const c=document.createElement('canvas');c.width=1440;c.height=1050;const ctx=c.getContext('2d');
 const stream=c.captureStream(8), chunks=[];const rec=new MediaRecorder(stream,{mimeType:'video/webm;codecs=vp8',videoBitsPerSecond:1500000});
 const done=new Promise(resolve=>rec.onstop=resolve);rec.ondataavailable=e=>chunks.push(e.data);
 rec.start();for(const f of items){const im=new Image();im.src=f.url;await im.decode();
 for(let j=0;j<32;j++){ctx.fillStyle='#17141b';ctx.fillRect(0,0,1440,1050);const scale=Math.min(1440/im.width,985/im.height);ctx.drawImage(im,(1440-im.width*scale)/2,0,im.width*scale,im.height*scale);
 ctx.fillStyle='#f7d9e7';ctx.font='23px sans-serif';ctx.fillText(f.caption,32,1020);await new Promise(r=>setTimeout(r,125))}}rec.stop();await done;
 return await new Promise(resolve=>{let rd=new FileReader();rd.onload=()=>resolve(rd.result.split(',')[1]);rd.readAsDataURL(new Blob(chunks,{type:'video/webm'}))})})(`+JSON.stringify(images)+')')
 await writeFile(path.join(evidence,'../walkthrough.webm'),Buffer.from(b64,'base64'))
}


