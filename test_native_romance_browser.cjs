// FILE: test_native_romance_browser.cjs
const fs=require('fs'),vm=require('vm'),assert=require('assert/strict'),{webcrypto,createHash}=require('crypto');
const root=process.env.SMBRIDGE_FIXTURE_ROOT;if(!root)throw Error('Set SMBRIDGE_FIXTURE_ROOT');
const scenario=process.env.NATIVE_SCENARIO||'romance';
assert(['romance','stock','jose','factory','grid'].includes(scenario));
const factory=scenario==='factory',grid=scenario==='grid';
const jose=scenario==='jose',stock=grid||jose||scenario==='stock';
const title=factory?'CFX + FM EP':stock?'JC FM Velvet Grand':'JC FM Romance';
const label=grid?title+' (Jose Edit - Grid Clean)':jose?title+' (Jose Edit)':title;
const packets=factory?429:stock?1191:1163;
const hash=grid?'c4113ae89ef609a7d6a1bb2357d7a59eb95b64f316f27e86353fa9dab6704974':factory?'e51069af3e959f5c4997ecefb1e242f4e890412d92b91ef75bb3f12cc1e76524':jose?'f7f3d856ec996b44a055fee084dce97044faa2953ce1fc0d2efe1d5e90a915aa':stock?'067a60915d776cd079cb02c7926bd3c1aabb1b40adef44fb5b1940e9f8e90791':'1c22ef7eee818d63899891f6f76f12660af01e1eda1bc20774f49a6eb03eda1b';
const original=fs.readFileSync(grid?process.env.SMBRIDGE_GRID_CLEAN:factory?root+'/dec26-designer/stock-reference/MONTAGE-M-capture.syx':jose?process.env.SMBRIDGE_JOSE_EDIT:root+'/dec26-designer/'+(stock?'native-stock-blend':'native-fm-romance')+'/'+title+'.syx');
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
 const partial=mode.startsWith('partial'),picker=mode==='picker'||mode==='partial-picker';
 let receive,reads=0,snapshot;
 const prompts=[],writes=[],source={id:'in',name:'MONTAGE M Port 1',manufacturer:'Yamaha',state:'connected',open:async()=>{},addEventListener:(type,f)=>receive=f,removeEventListener:()=>receive=null},target={id:'out',name:'MONTAGE M Port 1',manufacturer:'Yamaha',state:'connected',open:async()=>{},send:frame=>{
   if(frame[2]!==32)return writes.push(Buffer.from(frame));
   reads++;
   if(snapshot){
    for(const data of snapshot)receive({currentTarget:source,data});
    return;
   }
   // Reproduce a clean envelope around only the 20-byte Common name.
   const rows=partial&&reads<=2 ? [writes[0],writes.find(f=>f.subarray(8,12).equals(Buffer.from([6,0,0,0]))),writes.at(-1)] : writes;
   if(rows.length===3)assert.equal(Buffer.concat(rows).length,62);
   for(const data of rows)receive({currentTarget:source,data:Uint8Array.from(data)});
 }};
 if(mode==='wrong-target')target.name='MONTAGE M7 Port 1';
 const access={inputs:new Map([['in',source]]),outputs:new Map([['out',target]]),addEventListener(){},removeEventListener(){}};
 const ctx=vm.createContext({document:{getElementById:get,createElement:t=>new Element(t)},location:{hostname:'127.0.0.1',protocol:'http:'},navigator:{requestMIDIAccess:async()=>access},localStorage:{getItem:()=>null,setItem(){},removeItem(){}},atob,btoa,console,addEventListener(){},removeEventListener(){},Option:class{constructor(text,value){Object.assign(this,{text,value})}},crypto:webcrypto,ArrayBuffer,Uint8Array,Blob,DataView,Response,URL,URLSearchParams,confirm:msg=>{prompts.push(msg);return mode!=='cancel'},setTimeout:(f,ms)=>setTimeout(f,ms===8?0:ms),clearTimeout});
 ctx.window=ctx;vm.runInContext(html,ctx);vm.runInContext(fs.readFileSync('builder.js','utf8'),ctx);vm.runInContext(fs.readFileSync('midi_preview.js','utf8'),ctx);
 if(mode!=='offline')await get('midi-connect').onclick();
 if(mode.startsWith('orphan')){
  const passive=mode==='orphan-passive',frames=[];
  for(let start=0;start<original.length;){
   const end=original.indexOf(0xf7,start);assert(end>=start);
   frames.push(Uint8Array.from(original.subarray(start,end+1)));
   start=end+1;
  }
  const orphan=frames.filter(f=>f[8]!==0x16);
  assert.equal(frames.length-orphan.length,98);
  assert.equal(orphan.filter(f=>f[8]===0x36).length,18);
  assert.equal(orphan.length,1093);assert.equal(Buffer.concat(orphan).length,75330);
  const panel=tree(get('midi-panel')),button=name=>panel.find(e=>e.textContent===name);
  const save=button('Download capture .syx'),downloads=[];
  ctx.exportFile=blob=>downloads.push(blob);
  for(snapshot of [frames,orphan]){
   if(passive){
    await button('Start capture').onclick();
    for(const data of snapshot)receive({currentTarget:source,data});
   }else await button('Read current sound').onclick();
   if(snapshot===frames){
    assert(panel.some(e=>e.textContent.includes('Full engine inventory unverified')));
    assert(!save.disabled);save.onclick();
    assert.equal(createHash('sha256').update(Buffer.from(await downloads[0].arrayBuffer())).digest('hex'),hash);
   }else{
    assert(save.disabled,mode+' enabled incomplete download');
    save.onclick();assert.equal(downloads.length,1);
    assert(panel.some(e=>e.textContent.includes('Incomplete Performance')));
    assert(!panel.some(e=>e.textContent.includes('Read complete')));
   }
  }
  assert.equal(writes.length+prompts.length,0);assert.equal(reads,passive?0:2);
  console.log(mode,'passed; writes',writes.length);
  return;
 }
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
 if(picker){
  const picker=tree(get('midi-panel')).find(e=>e.textContent==='Verified capture for audition ').children[0];
  picker.files=[{size:bytes.length,arrayBuffer:async()=>ab(bytes)}];
  await picker.onchange();
 }else{
  await get('local-syx').onchange({target:{files:[{name:title+'.syx',size:bytes.length,arrayBuffer:async()=>ab(bytes)}],value:''}});
  const stage=tree(get('collection')).find(e=>e.textContent==='Check & Sync');assert(stage);
  await stage.onclick();
 }
 const panel=tree(get('midi-panel')),row=tree(get('collection'));
 if(mode==='wrong-target'){
  assert(row.some(e=>e.textContent.includes(label)&&e.textContent.includes('Connect exactly one')));
  assert.equal(prompts.length+reads+writes.length,0);
 }else if(['unknown','tampered','reference','offline'].includes(mode)){
  const msg=mode==='offline'?'Verified native capture: '+label:'differs from the verified preview';
  assert(panel.some(e=>e.textContent.includes(msg)));
  assert(row.some(e=>e.textContent.includes(msg)));
  if(mode==='offline')assert(row.some(e=>e.textContent==='Open MIDI settings'&&!e.hidden));
  assert.equal(writes.length+reads+prompts.length,0);
  assert(panel.find(e=>e.textContent==='Audition captured sound').disabled);
 }else{
  if(picker){
   assert.equal(writes.length+reads+prompts.length,0);
   const audition=panel.find(e=>e.textContent==='Audition '+label);assert(audition&&!audition.disabled);
   await audition.onclick();
  }
  assert.equal(prompts.length,1);
  assert(prompts[0].includes(label+' to MONTAGE M Port 1 (Yamaha)'));
  assert(prompts[0].includes('temporary sound')&&prompts[0].includes('not Store'));
  assert.equal(writes.length,mode==='cancel'?0:packets);
  assert.equal(reads,mode==='cancel'?0:1);
  if(writes.length){
   assert.equal(createHash('sha256').update(Buffer.concat(writes)).digest('hex'),hash);
   if(partial){
    const save=panel.find(e=>e.textContent==='Download capture .syx');
    const read=panel.find(e=>e.textContent==='Read current sound');
    const downloads=[];ctx.exportFile=blob=>downloads.push(blob);
    const result='3 / 1191 exact blocks. Missing 1188';
    assert(panel.some(e=>e.textContent.includes(result)));
    if(!picker)assert(row.some(e=>e.textContent.includes(result)));
    assert(save.disabled,'incomplete readback enabled Settings download');
    assert(!row.some(e=>e.textContent.startsWith('Download readback #')));
    save.onclick();assert.equal(downloads.length,0);
    assert(!read.disabled);await read.onclick();
    assert(save.disabled);save.onclick();assert.equal(downloads.length,0);
    await read.onclick();assert(!save.disabled);save.onclick();
    assert.equal(downloads.length,1);
    assert.equal(createHash('sha256').update(Buffer.from(await downloads[0].arrayBuffer())).digest('hex'),hash);
    assert(panel.some(e=>e.textContent.includes('Manual read')));
    assert(!tree(get('collection')).some(e=>e.textContent.startsWith('Download readback #')));
    assert.equal(reads,3);
    // A separate standalone read uses the shared Performance layout.
    await read.onclick();assert(!save.disabled);assert.equal(reads,4);
   }else{
    const result=label+' · Readback: '+packets+' / '+packets+' exact blocks.';
    assert(panel.some(e=>e.textContent.includes(result)&&e.textContent.includes('Check the M6 for '+title+' and listen')));
    if(!picker){
     assert(row.some(e=>e.textContent.includes(result)));
     assert(row.some(e=>e.textContent.startsWith('Download readback #')&&!e.disabled));
    }
    if(mode==='good'){
     const save=row.find(e=>e.textContent.startsWith('Download readback #'));
     const downloads=[];ctx.exportFile=blob=>downloads.push(blob);
     save.onclick();assert.equal(downloads.length,1);
     assert.equal(createHash('sha256').update(Buffer.from(await downloads[0].arrayBuffer())).digest('hex'),hash);
     await panel.find(e=>e.textContent==='Read current sound').onclick();
     save.onclick();assert.equal(downloads.length,1);
     assert(!panel.find(e=>e.textContent==='Download capture .syx').disabled);
     assert(panel.some(e=>e.textContent.includes('Manual read')));
     assert(!tree(get('collection')).some(e=>e.textContent.startsWith('Download readback #')));
    }
   }
  }
 }
 console.log(mode,'passed; writes',writes.length);
}
(async()=>{
 if(jose)for(const mode of ['orphan-manual','orphan-passive'])await test(mode);
 for(const mode of ['reference','tampered','cancel','good',...(grid?['unknown','wrong-target','picker','partial-row']:[]),...(jose?['unknown','picker','switch','offline','partial-row','partial-picker']:[])])await test(mode)})().catch(e=>{console.error(e);process.exitCode=1});
