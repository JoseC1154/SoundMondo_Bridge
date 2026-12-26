const fs=require('fs'), vm=require('vm'), assert=require('assert/strict'), {webcrypto}=require('crypto');
const ab=b=>Uint8Array.from(b).buffer;
const fixtureRoot=process.env.SMBRIDGE_FIXTURE_ROOT;
if(!fixtureRoot||!process.env.BRIDGE_URL)throw Error('Set SMBRIDGE_FIXTURE_ROOT and BRIDGE_URL for the local simulation.');
const fixture=path=>require('path').join(fixtureRoot,path);
const scenario=process.env.SMBRIDGE_SCENARIO||'single';
const cases={
 single:{id:88583,title:'Poly Sine',dir:'dec26-general/88583',packets:261,sha:'cd0d088dd36fa5833f22f6f48d1b375a02962f36096029a72233a8d81940bf34'},
 synthetic2:{id:991002,title:'Test AWM2 Layers',dir:'dec26-multi/synthetic2',packets:399,sha:'eee709532d0c3fd3794b600d6ff11c4ebe01aef222d402395ae3d3841e1099dd'},
 synthetic3:{id:991003,title:'Test AWM2 Layers',dir:'dec26-multi/synthetic3',packets:537,sha:'739d3a0058ad24755301df56ca9bcef398c1ec61b636fb8105721e0e34622d94'},
 synthetic4:{id:991004,title:'Test AWM2 Layers',dir:'dec26-multi/synthetic4',packets:675,sha:'8a05226c2ab9f759a2a364432e593fb636795a159730fc2c527dc7d5285b4aed'},
 designed2:{title:'Layered Sine Pad',dir:'dec26-multi/designed2',packets:399,sha:'748c4684efe3b80b27a5d9a36106666636458730de8346caf36ced85572b8051',local:true},
 designed3:{title:'Warm EP Str Pad',dir:'dec26-wavecatalog/designed3',packets:537,sha:'f0418d00a7260099b5c84a4c6419b4ade10afcf975a3648e3cfee255bd712ddf',local:true}
};
const current=cases[scenario];if(!current)throw Error('Unknown simulation scenario.');
const original=fs.readFileSync(fixture(current.dir+'/original.syx'));
const blocked=fs.readFileSync(fixture(scenario==='single'?'dec26-general/85015/original.syx':'dec26-multi/73693/original.syx'));
const good=fs.readFileSync(fixture('dec25-capture/second/MONTAGE-M-capture 12_24 2.syx'));
const bad=fs.readFileSync(fixture('dec25-capture/MONTAGE-M-capture 12_24.syx'));
const frames=raw=>{const rows=[];for(let start=0,end;start<raw.length;start=end+1){end=raw.indexOf(0xf7,start);rows.push(Uint8Array.from(raw.subarray(start,end+1)));}return rows};
const html=fs.readFileSync('index.html','utf8'), inline=html.match(/<script>([\s\S]*?)<\/script>/)[1];
const forgeSource=fs.readFileSync(fixture('dec25-input/forge.html'),'utf8').match(/<script>([\s\S]*?)<\/script>/)[1];
let stub; stub=new Proxy(()=>stub,{get:(t,k)=>k==='getItem'?()=>null:k===Symbol.iterator?function*(){}:k===Symbol.toPrimitive?()=>"":stub,set:()=>true});
const forgeCtx=vm.createContext({localStorage:stub,document:stub,window:stub,location:stub,console,atob,btoa,Uint8Array,TextDecoder,TextEncoder});
try{vm.runInContext(forgeSource,forgeCtx)}catch(e){}
function forgeConvert(raw,name){
 forgeCtx.raw=raw;forgeCtx.name=name;
 return vm.runInContext("(()=>{const item={raw,size:raw.length,name,analysis:parseSoundmondo(raw)};const gate=exportAssessment(item);if(!gate.ok)throw Error(gate.reason);return Uint8Array.from(firstDpfmBlob(buildY2LForItem(item,gate))).buffer})()",forgeCtx)
}
class Element{
 constructor(tag){this.tag=tag; this.children=[]; this.value='';this.textContent='';this.hidden=false;this.disabled=false;}
 append(...els){this.children.push(...els)}
 replaceChildren(...els){this.children=els}
 setAttribute(){}
 scrollIntoView(){}
 focus(){}
}
function tree(el){return [el,...el.children.flatMap(tree)]}
async function test(mode){
 const elements=new Map();
 const get=id=>{if(!elements.has(id))elements.set(id,new Element(id));return elements.get(id)};
 const listeners=new Map();
 const add=(type,func)=>{if(!listeners.has(type))listeners.set(type,new Set());listeners.get(type).add(func)};
 const remove=(type,func)=>listeners.get(type)?.delete(func);
 const broadcast=(type,event)=>{for(const callback of listeners.get(type)??[])callback(event)};
 get('forge').contentWindow={postMessage(msg){setImmediate(()=>{
  try{const bytes=forgeConvert(new Uint8Array(msg.bytes),msg.name);broadcast('message',{source:get('forge').contentWindow,data:{type:'legacy-dpfm-result',id:msg.id,bytes}})}
  catch(err){broadcast('message',{source:get('forge').contentWindow,data:{type:'legacy-dpfm-result',id:msg.id,error:err.message}})}
 })}};
 let reads=0,writes=[];
 const source={id:'input',name:'MONTAGE M Port 1',manufacturer:'Yamaha',state:'connected',open:async()=>{},addEventListener:(t,f)=>add('midi',f),removeEventListener:(t,f)=>remove('midi',f)};
 const target={id:'output',name:'MONTAGE M Port 1',manufacturer:'Yamaha',state:'connected',open:async()=>{},send(msg){
  const d=Uint8Array.from(msg);
  if(d.length===11 && d[2]===0x20){
   reads++;
   let rows;
   if(mode.startsWith('auto')) {
     rows=reads<=2?frames(bad):reads===3?(mode==='auto-fail'?frames(bad):frames(good)):writes.slice(263);
   } else rows=mode==='bad' || (mode==='changed'&&reads===2)?frames(bad):reads>=3&&writes.length?writes:frames(good);
   setImmediate(()=>rows.forEach(data=>broadcast('midi',{currentTarget:source,data})))
  }else writes.push(d);
 }};
 const access={inputs:new Map([['input',source]]),outputs:new Map([['output',target]]),addEventListener(){},removeEventListener(){}};
 const actualFetch=async (path,options)=>{
  if(path.startsWith('/api/sounds'))return new Response(JSON.stringify({sounds:[{id:current.id||991010,name:current.title,model:'MODX',supported:true},{id:123,name:'Other',model:'MODX',supported:true}],more:false}),{headers:{'Content-Type':'application/json'}});
  if(path.startsWith('/api/sysex'))return new Response(mode==='blocked'?blocked:original);
  const response=await fetch(process.env.BRIDGE_URL+path,{...options,headers:{...options.headers,Origin:process.env.BRIDGE_URL}});
  if(mode==='tampered'&&path==='/api/experimental-awm2-audition'&&response.ok){const bytes=new Uint8Array(await response.arrayBuffer());bytes[7]^=1;return new Response(bytes);}
  return response;
 };
 const ctx=vm.createContext({document:{getElementById:get,createElement:t=>new Element(t)},location:{hostname:'127.0.0.1',protocol:'http:'},navigator:{requestMIDIAccess:async()=>access},localStorage:{getItem:()=>null,setItem(){},removeItem(){}},atob,btoa,console,addEventListener:add,removeEventListener:remove,Option:class{constructor(text,value){Object.assign(this,{text,value})}},crypto:webcrypto,ArrayBuffer,Uint8Array,Blob,DataView,Response,URL,URLSearchParams,fetch:actualFetch,confirm:()=>mode!=='cancel',setTimeout:(f,ms)=>setTimeout(f,ms===8?0:ms),clearTimeout});
 ctx.window=ctx;
 vm.runInContext(inline,ctx);vm.runInContext(fs.readFileSync('builder.js','utf8'),ctx);vm.runInContext(fs.readFileSync('midi_preview.js','utf8'),ctx);
 if(mode.startsWith('auto')) {
  const file=tree(get('midi-panel')).find(e=>e.tag==='label'&&e.textContent.includes('Optional automatic Init')).children[0];
  file.files=[{arrayBuffer:async()=>ab(good)}];await file.onchange();
  assert(tree(get('midi-panel')).some(e=>e.textContent.includes('Verified Init remembered locally')));
 }
 await get('midi-connect').onclick();assert.match(get('midi-status').textContent,/MIDI connected/);
 let buttons;
 if(current.local){
   const input=get('local-syx'),bytes=mode==='blocked'?blocked:original;
   await input.onchange({target:{files:[{name:current.title+'.syx',size:bytes.length,arrayBuffer:async()=>ab(bytes)}],value:''}});
   buttons=tree(get('collection')).filter(e=>e.tag==='button');
 }else{
   get('user-id').value='21398';
   await vm.runInContext("list('21398',1)",ctx);
   buttons=tree(get('sounds')).filter(e=>e.tag==='button');
 }
 const trial=buttons.find(b=>b.textContent==='Check & Sync (experimental)');assert(trial);
 await trial.onclick();
 const statuses=tree(get('midi-panel')).map(e=>e.textContent);
 const expected={tampered:'Unexpected candidate fingerprint.',blocked:scenario==='single'?'Arp scene recall is not verified':'Unmapped legacy oscillator reserved field',cancel:'Experimental audition cancelled.',bad:'or remember a verified Init capture.',changed:'The M6 starting state changed.',good:`Readback: ${current.packets} / ${current.packets} exact blocks.`,auto:`Readback: ${current.packets} / ${current.packets} exact blocks.`,'auto-fail':`Temporary Init may have been written; ${current.title} was not sent.`};
 assert(statuses.some(s=>s.includes(expected[mode])),JSON.stringify(statuses));
 assert.equal(reads,{tampered:1,blocked:0,cancel:0,bad:1,changed:2,good:3,auto:4,'auto-fail':3}[mode]);
 assert.equal(writes.length,mode==='good'?current.packets:mode==='auto'?263+current.packets:mode==='auto-fail'?263:0);
 if(mode.startsWith('auto'))assert.equal(Buffer.concat(writes.slice(0,263).map(x=>Buffer.from(x))).compare(good),0);
 if(mode==='good'||mode==='auto')assert.equal(require('crypto').createHash('sha256').update(Buffer.concat(writes.slice(mode==='auto'?263:0).map(x=>Buffer.from(x)))).digest('hex'),current.sha);
 console.log(mode,'passed: reads',reads,'writes',writes.length);
}
(async()=>{for(const mode of ['blocked','cancel','bad','tampered','changed','good','auto','auto-fail'])await test(mode)})().catch(e=>{console.error(e);process.exitCode=1});
