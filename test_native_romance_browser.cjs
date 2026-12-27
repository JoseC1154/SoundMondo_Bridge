// FILE: test_native_romance_browser.cjs
const fs=require('fs'),vm=require('vm'),assert=require('assert/strict'),{webcrypto,createHash}=require('crypto');
const root=process.env.SMBRIDGE_FIXTURE_ROOT;if(!root)throw Error('Set SMBRIDGE_FIXTURE_ROOT');
const scenario=process.env.NATIVE_SCENARIO||'romance';
assert(['romance','stock','jose'].includes(scenario));
const jose=scenario==='jose',stock=jose||scenario==='stock';
const title=stock?'JC FM Velvet Grand':'JC FM Romance';
const label=jose?title+' (Jose Edit)':title;
const packets=stock?1191:1163;
const hash=jose?'f7f3d856ec996b44a055fee084dce97044faa2953ce1fc0d2efe1d5e90a915aa':stock?'067a60915d776cd079cb02c7926bd3c1aabb1b40adef44fb5b1940e9f8e90791':'1c22ef7eee818d63899891f6f76f12660af01e1eda1bc20774f49a6eb03eda1b';
const original=fs.readFileSync(jose?process.env.SMBRIDGE_JOSE_EDIT:root+'/dec26-designer/'+(stock?'native-stock-blend':'native-fm-romance')+'/'+title+'.syx');
assert.equal(createHash('sha256').update(original).digest('hex'),hash);
const reference=fs.readFileSync(root+'/dec26-designer/live-captures/MONTAGE-M-capture my Dx beaut.syx');
const ab=b=>Uint8Array.from(b).buffer;
const html=fs.readFileSync('index.html','utf8').match(/<script>([\s\S]*?)<\/script>/)[1];
class Element{
 constructor(tag){this.tag=tag;this.children=[];this.value='';this.textContent='';this.disabled=false;}
 append(...e){this.children.push(...e)} replaceChildren(...e){this.children=e} setAttribute(){} scrollIntoView(){} focus(){}
}
const tree=e=>[e,...e.children.flatMap(tree)];
async function test(mode){
 const byId=new Map(),get=id=>{if(!byId.has(id))byId.set(id,new Element(id));return byId.get(id)};
 const prompts=[],writes=[],source={id:'in',name:'MONTAGE M Port 1',manufacturer:'Yamaha',state:'connected',open:async()=>{},addEventListener(){},removeEventListener(){}},target={id:'out',name:'MONTAGE M Port 1',manufacturer:'Yamaha',state:'connected',open:async()=>{},send:frame=>writes.push(Buffer.from(frame))};
 const access={inputs:new Map([['in',source]]),outputs:new Map([['out',target]]),addEventListener(){},removeEventListener(){}};
 const ctx=vm.createContext({document:{getElementById:get,createElement:t=>new Element(t)},location:{hostname:'127.0.0.1',protocol:'http:'},navigator:{requestMIDIAccess:async()=>access},localStorage:{getItem:()=>null,setItem(){},removeItem(){}},atob,btoa,console,addEventListener(){},removeEventListener(){},Option:class{constructor(text,value){Object.assign(this,{text,value})}},crypto:webcrypto,ArrayBuffer,Uint8Array,Blob,DataView,Response,URL,URLSearchParams,confirm:msg=>{prompts.push(msg);return mode!=='cancel'},setTimeout:(f,ms)=>setTimeout(f,ms===8?0:ms),clearTimeout});
 ctx.window=ctx;vm.runInContext(html,ctx);vm.runInContext(fs.readFileSync('builder.js','utf8'),ctx);vm.runInContext(fs.readFileSync('midi_preview.js','utf8'),ctx);
 await get('midi-connect').onclick();
 let bytes=original;
 if(mode==='reference')bytes=reference;
 if(mode==='tampered'){bytes=Buffer.from(original);bytes[100]^=1;}
 if(mode==='unknown'){
  // Change a payload byte and repair its checksum. Layout and size still match.
  bytes=Buffer.from(original);
  const start=bytes.indexOf(0xf7)+1,end=bytes.indexOf(0xf7,start);
  assert(end>start+13);
  bytes[start+12]=(bytes[start+12]+1)%128;
  bytes[end-1]=(bytes[end-1]+127)%128;
  assert.equal(bytes.subarray(start+7,end).reduce((a,b)=>a+b,0)%128,0);
 }
 if(mode==='switch'){
  const prior=fs.readFileSync(root+'/dec26-designer/native-stock-blend/'+title+'.syx');
  await ctx.bridgeStageLocalM6(ab(prior));
  assert(tree(get('midi-panel')).some(e=>e.textContent==='Audition '+title));
 }
 if(mode==='picker'){
  const picker=tree(get('midi-panel')).find(e=>e.textContent==='Verified capture for audition ').children[0];
  picker.files=[{size:bytes.length,arrayBuffer:async()=>ab(bytes)}];
  await picker.onchange();
 }else{
  await get('local-syx').onchange({target:{files:[{name:title+'.syx',size:bytes.length,arrayBuffer:async()=>ab(bytes)}],value:''}});
  const stage=tree(get('collection')).find(e=>e.textContent==='Check native capture');assert(stage);
  await stage.onclick();
 }
 assert.equal(writes.length,0);assert.equal(prompts.length,0);
 const panel=tree(get('midi-panel'));
 if(['unknown','tampered','reference'].includes(mode)){
  assert(panel.some(e=>e.textContent.includes('differs from the verified preview')));
  assert(panel.find(e=>e.textContent==='Audition captured sound').disabled);
 }else{
  const audition=panel.find(e=>e.textContent==='Audition '+label);assert(audition&&!audition.disabled);
  await audition.onclick();
  assert.equal(prompts.length,1);
  assert(prompts[0].includes(label+' to MONTAGE M Port 1 (Yamaha)'));
  assert(prompts[0].includes('temporary sound')&&prompts[0].includes('not Store'));
  assert.equal(writes.length,mode==='cancel'?0:packets);
  if(writes.length)assert.equal(createHash('sha256').update(Buffer.concat(writes)).digest('hex'),hash);
 }
 console.log(mode,'passed; writes',writes.length);
}
(async()=>{for(const mode of ['reference','tampered','cancel','good',...(jose?['unknown','picker','switch']:[])])await test(mode)})().catch(e=>{console.error(e);process.exitCode=1});
