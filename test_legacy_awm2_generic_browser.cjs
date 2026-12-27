// FILE: test_legacy_awm2_generic_browser.cjs
const fs=require('fs'), vm=require('vm'), assert=require('assert/strict'), {webcrypto}=require('crypto');
const ab=b=>Uint8Array.from(b).buffer;
const fixtureRoot=process.env.SMBRIDGE_FIXTURE_ROOT;
if(!fixtureRoot||!process.env.BRIDGE_URL)throw Error('Set SMBRIDGE_FIXTURE_ROOT and BRIDGE_URL for the local simulation.');
const fixture=path=>require('path').join(fixtureRoot,path);
const scenario=process.env.SMBRIDGE_SCENARIO||'single';
const cases={
 ruben:{owner:6460,id:131049,title:'Ruben Salsa',dir:'dec25-input',packets:1218,sha:'5aaa13c648a5cae9635df898c726ef92ade891574aa06c22c9df84efe80d41d4'},
 cj:{owner:6460,id:75228,title:'*CJ WorShip Pad*',dir:'dec25-cj-pad',packets:675,sha:'4fa3aebea55cab9a4514c9e37c86a1b61813598506520344fb4eace9d7a7479a'},
 tutorial:{owner:32,id:93680,title:'String Creator~1',dir:'dec26-third/93680',packets:261,sha:'df2ac79e26d6807040be6a1048ef361306e9fa60644e59440ed7e7caaeb5b3b4'},
 single:{id:88583,title:'Poly Sine',dir:'dec26-general/88583',packets:261,sha:'cd0d088dd36fa5833f22f6f48d1b375a02962f36096029a72233a8d81940bf34'},
 synthetic2:{id:991002,title:'Test AWM2 Layers',dir:'dec26-multi/synthetic2',packets:399,sha:'eee709532d0c3fd3794b600d6ff11c4ebe01aef222d402395ae3d3841e1099dd'},
 synthetic3:{id:991003,title:'Test AWM2 Layers',dir:'dec26-multi/synthetic3',packets:537,sha:'739d3a0058ad24755301df56ca9bcef398c1ec61b636fb8105721e0e34622d94'},
 synthetic4:{id:991004,title:'Test AWM2 Layers',dir:'dec26-multi/synthetic4',packets:675,sha:'8a05226c2ab9f759a2a364432e593fb636795a159730fc2c527dc7d5285b4aed'},
 synthetic5:{id:991005,title:'Test AWM2 Layers',dir:'dec26-eight/synthetic5',packets:813,sha:'bf60b672a1a695236b53ae6f4462d6064b148a46f61e4a7039976b83e2c26583'},
 synthetic6:{id:991006,title:'Test AWM2 Layers',dir:'dec26-eight/synthetic6',packets:951,sha:'979b443bbaf47f494b6852f2ddba2ffe24f468bc83edd5bbfe384b8688340f38'},
 synthetic7:{id:991007,title:'Test AWM2 Layers',dir:'dec26-eight/synthetic7',packets:1089,sha:'77f51613db6ada8f7a0bdc97ea870b5e3dfe4a49abc284d2838a50e9f63997aa'},
 synthetic8:{id:991008,title:'Test AWM2 Layers',dir:'dec26-eight/synthetic8',packets:1227,sha:'74c188fbbcab01c13557d110f247cc0de3ba4d31e497238fd9461727b9688434'},
 designed8:{title:'JC Eight Layer Test',dir:'dec26-eight/designed8',packets:1227,sha:'2b91c806dfa7812a7c3d8c8ced146ff35fd104f610b65faf4516ce6cc891cc49',local:true},
 designed2:{title:'Layered Sine Pad',dir:'dec26-multi/designed2',packets:399,sha:'748c4684efe3b80b27a5d9a36106666636458730de8346caf36ced85572b8051',local:true},
 designed3:{title:'Warm EP Str Pad',dir:'dec26-wavecatalog/designed3',packets:537,sha:'f0418d00a7260099b5c84a4c6419b4ade10afcf975a3648e3cfee255bd712ddf',local:true},
 designer:{title:'Warm EP Str Pad',dir:'dec26-wavecatalog/designed3',packets:537,sha:'217896963830c401774653f394617eddb280cda278fa4a393ea7fb91ccbda73a',local:true,designer:true},
 fivepart:{id:149747,title:'Five-Part test',dir:'dec26-user-149747',packets:0}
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
 click(){}
}
function tree(el){return [el,...el.children.flatMap(tree)]}
async function test(mode){
 const downloads=[];
 class CaptureURL extends URL{static createObjectURL(blob){downloads.push(blob);return "blob:simulation";}static revokeObjectURL(){}}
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
 let reads=0,writes=[],prompts=[];
 const source={id:'input',name:'MONTAGE M Port 1',manufacturer:'Yamaha',state:'connected',open:async()=>{},addEventListener:(t,f)=>add('midi',f),removeEventListener:(t,f)=>remove('midi',f)};
 const target={id:'output',name:'MONTAGE M Port 1',manufacturer:'Yamaha',state:'connected',open:async()=>{},send(msg){
  const d=Uint8Array.from(msg);
  if(d.length===11 && d[2]===0x20){
   reads++;
   let rows;
   if(mode.startsWith('auto')) {
     rows=reads<=2?frames(bad):reads===3?(mode==='auto-fail'?frames(bad):frames(good)):writes.slice(263);
   } else rows=mode==='bad' || (mode==='changed'&&reads===2)?frames(bad):reads>=3&&writes.length?writes:frames(good);
   if(mode==='partial' && reads===3)rows=rows.filter((_,i)=>i!==rows.length-2);
   setImmediate(()=>rows.forEach(data=>broadcast('midi',{currentTarget:source,data})))
  }else writes.push(d);
 }};
 const access={inputs:new Map([['input',source]]),outputs:new Map([['output',target]]),addEventListener(){},removeEventListener(){}};
 const actualFetch=async (path,options)=>{
  if(path.startsWith('/api/sounds'))return new Response(JSON.stringify({sounds:[{id:current.id||991010,name:current.title,model:'MODX',supported:true},{id:123,name:'Other',model:'MODX',supported:true}],more:false}),{headers:{'Content-Type':'application/json'}});
  if(path.startsWith('/api/sysex'))return new Response(mode==='blocked'?blocked:original);
  const response=await fetch(process.env.BRIDGE_URL+path,{...options,headers:{...options.headers,Origin:process.env.BRIDGE_URL}});
  if(mode==='stale'&&path==='/api/experimental-awm2-check'&&response.ok){
    const result=await response.json();result.candidate_sha256='a'.repeat(64);return new Response(JSON.stringify(result));
  }
  if(mode==='tampered'&&path==='/api/experimental-awm2-audition'&&response.ok){const bytes=new Uint8Array(await response.arrayBuffer());bytes[7]^=1;return new Response(bytes);}
  return response;
 };
 const ctx=vm.createContext({document:{getElementById:get,createElement:t=>new Element(t)},location:{hostname:'127.0.0.1',protocol:'http:'},navigator:{requestMIDIAccess:async()=>access},localStorage:{getItem:()=>null,setItem(){},removeItem(){}},atob,btoa,console,addEventListener:add,removeEventListener:remove,Option:class{constructor(text,value){Object.assign(this,{text,value})}},crypto:webcrypto,ArrayBuffer,Uint8Array,Blob,DataView,Response,URL:CaptureURL,URLSearchParams,fetch:actualFetch,confirm:msg=>{prompts.push(msg);return mode!=='cancel'},setTimeout:(f,ms)=>setTimeout(f,ms===8||ms===15000?0:ms),clearTimeout});
 ctx.window=ctx;
 vm.runInContext(inline,ctx);vm.runInContext(fs.readFileSync('builder.js','utf8'),ctx);vm.runInContext(fs.readFileSync('midi_preview.js','utf8'),ctx);
 if(mode.startsWith('auto')) {
  const file=tree(get('midi-panel')).find(e=>e.tag==='label'&&e.textContent.includes('Optional automatic Init')).children[0];
  file.files=[{arrayBuffer:async()=>ab(good)}];await file.onchange();
  assert(tree(get('midi-panel')).some(e=>e.textContent.includes('Verified Init remembered locally')));
 }
 if(mode!=='offline'){await get('midi-connect').onclick();assert.match(get('midi-status').textContent,/MIDI connected/);}
 let buttons;
 if(current.local){
   const input=get('local-syx'),bytes=mode==='blocked'?blocked:original;
   await input.onchange({target:{files:[{name:current.title+'.syx',size:bytes.length,arrayBuffer:async()=>ab(bytes)}],value:''}});
   buttons=tree(get('collection')).filter(e=>e.tag==='button');
 }else{
   get('user-id').value=String(current.owner||21398);
   await vm.runInContext("list('"+get('user-id').value+"',1)",ctx);
   buttons=tree(get('sounds')).filter(e=>e.tag==='button');
 }
 let trial;
 if(current.designer){
   await buttons.find(b=>b.textContent==='Sound Designer').onclick();
   const content=get('designer-content'), note=get('designer-status');
   const button=name=>tree(content).find(e=>e.tag==='button'&&e.textContent===name);
   const sliders=()=>tree(content).filter(e=>e.tag==='input'&&e.type==='range');
   assert.equal(writes.length,0);assert.equal(reads,0);
   if(mode==='blocked'){assert.match(note.textContent,/Unmapped legacy oscillator reserved field/);console.log('designer blocked passed: reads 0 writes 0');return;}
   assert.deepEqual(sliders().map(e=>e.value),['74','40','45']);
   assert(button('Check & Sync draft').disabled);
   sliders()[2].value='15';sliders()[2].oninput();assert(button('Check & Sync draft').disabled);
   await button('Verify mix').onclick();
   assert.match(note.textContent,/Verified: Part 3 45 → 15/);
   assert.equal(writes.length,0);assert.equal(reads,0);
   assert(!button('Download draft .syx').disabled);assert(!button('Check & Sync draft').disabled);
   if(mode==='reset'){
     await button('Download draft .syx').onclick();
     assert.equal(downloads.length,1);
     assert.equal(require('crypto').createHash('sha256').update(Buffer.from(await downloads[0].arrayBuffer())).digest('hex'),'cf6149b8f57d3f4ad464043c7de827dd02d2e3b8e6a0dc16fe6ab0debf09a7fe');
     sliders()[2].value='20';sliders()[2].oninput();assert(button('Check & Sync draft').disabled);
     await button('Reset original levels').onclick();assert.deepEqual(sliders().map(e=>e.value),['74','40','45']);
     assert(button('Check & Sync draft').disabled);assert.equal(writes.length,0);console.log('designer download and reset passed: reads 0 writes 0');return;
   }
   trial=button('Check & Sync draft');
 } else trial=buttons.find(b=>b.textContent==='Check & Sync');
 assert(trial);await trial.onclick();
 if(mode==='offline'){
   assert.equal(prompts.length+reads+writes.length,0);
   const row=tree(get(current.local?'collection':'sounds'));
   assert(row.some(e=>e.textContent.includes('Checked MODX conversion:')));
   assert(row.some(e=>e.textContent==='Open MIDI settings'&&!e.hidden));
   console.log('offline passed: reads 0 writes 0');return;
 }
 assert.equal(prompts.length,['blocked','oversize','stale'].includes(mode)?0:1);
 if(prompts.length)assert.match(prompts[0],/Port 1 .*monitoring volume low.*never Stores/);
 if(!current.designer && mode==='good') {
   const list=tree(get(current.local?'collection':'sounds'));
   assert(list.some(e=>e.textContent.includes('exact blocks. Missing 0, changed 0, additional 0')));
   assert(list.some(e=>e.textContent.startsWith('Download readback #')&&!e.disabled));
 }

 const statuses=tree(get('midi-panel')).map(e=>e.textContent);
 if(mode==='partial'){
   assert(tree(get('midi-panel')).find(e=>e.textContent==='Download capture .syx').disabled);
   const list=tree(get(current.local?'collection':'sounds'));
   assert(!list.some(e=>e.textContent.startsWith('Download readback #')));
   assert(list.some(e=>e.textContent.includes('Missing 1, changed 0, additional 0')));
   assert.equal(downloads.length,0);
 }
 const expected={partial:'Missing 1, changed 0, additional 0',oversize:'Arp scene recall is not verified',stale:'The reviewed Sound Designer draft changed.',tampered:'Unexpected candidate fingerprint.',blocked:scenario==='single'?'Arp scene recall is not verified':'Unmapped legacy oscillator reserved field',cancel:'Experimental audition cancelled.',bad:'or remember a verified Init capture.',changed:'The M6 starting state changed.',good:`Readback: ${current.packets} / ${current.packets} exact blocks.`,auto:`Readback: ${current.packets} / ${current.packets} exact blocks.`,'auto-fail':`Temporary Init may have been written; ${current.title}${current.designer?' (mix draft)':''} was not sent.`};
 assert(statuses.some(s=>s.includes(expected[mode])),JSON.stringify(statuses));
 if(current.designer)assert(get('designer-status').textContent.includes(expected[mode]));
 if(mode==='good'||mode==='auto')
   assert(!tree(get('midi-panel')).find(e=>e.textContent==='Download capture .syx').disabled);
 assert.equal(reads,{partial:3,oversize:0,stale:0,tampered:1,blocked:0,cancel:0,bad:1,changed:2,good:3,auto:4,'auto-fail':3}[mode]);
 assert.equal(writes.length,mode==='good'||mode==='partial'?current.packets:mode==='auto'?263+current.packets:mode==='auto-fail'?263:0);
 if(mode.startsWith('auto'))assert.equal(Buffer.concat(writes.slice(0,263).map(x=>Buffer.from(x))).compare(good),0);
 if(mode==='good'||mode==='auto'||mode==='partial')assert.equal(require('crypto').createHash('sha256').update(Buffer.concat(writes.slice(mode==='auto'?263:0).map(x=>Buffer.from(x)))).digest('hex'),current.sha);
 console.log(mode,'passed: reads',reads,'writes',writes.length);
}
(async()=>{for(const mode of (current.owner?['offline','cancel','good','auto']:scenario==='fivepart'?['oversize']:[...(['single','designed8'].includes(scenario)?['offline','partial']:[]),'blocked','cancel','bad','tampered','changed','good','auto','auto-fail',...(current.designer?['reset','stale']:[])]))await test(mode)})().catch(e=>{console.error(e);process.exitCode=1});
