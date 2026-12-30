// FILE: test_midi_safety.cjs
// Node only. Never opens Web MIDI. Synthetic framing and test-only digest stand-ins.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs'), vm = require('node:vm');
const read = file => fs.readFileSync(file,'utf8');
const scripts = [read('index.html').match(/<script>([\s\S]*?)<\/script>/)[1],
  read('builder.js'), read('midi_preview.js')];
const sound = {model:'MMONTAGEM',id:150280,name:'Test'};
const label = 'MONTAGE M6 Port 1';
const tick = () => new Promise(resolve=>setImmediate(resolve));
function stream(size,count) {
  const data = new Uint8Array(size);
  let at=0;
  for(let i=0;i<count;i++){
    const key=i===0?[4,4,0,0]:i===count-1?[5,4,0,0]:[6,Math.floor((i-1)/128),(i-1)%128,0];
    const body=i===0||i===count-1?0:Math.ceil((size-at-14*(count-i))/(count-i-1));
    const frame=[13,...key,...Array(body).fill(i&127)];
    data.set([240,67,0,127,28,0,frame.length,...frame,-frame.reduce((a,b)=>a+b,0)&127,247],at);
    at+=frame.length+9;
  }
  assert.equal(at,size);
  return data.buffer;
}
const local = stream(29171,429), remote = stream(15419,235);
const hashes = {
  8682:'5979e6d005ebfd498f28a2ef156f01deee49ccaf3b841819410a836ff19c10be',
  14969:'1b8bb1385d3f17b586b824b03c5c283e088c8eb391af23137ab2fb587619119b',
  29171:'e51069af3e959f5c4997ecefb1e242f4e890412d92b91ef75bb3f12cc1e76524',
  15419:'8a0d3a7cfaf5dc92d4f964ab887ad85d9415d8dfefe67489b4f5dac12d20adf7'
};
class Element {
  children=[]; textContent=''; value='';
  append(...children){this.children.push(...children)}
  replaceChildren(...children){this.children=children}
  setAttribute(){} scrollIntoView(){}
}
const tree = e=>[e,...e.children.flatMap(tree)];
async function setup(out={},saved=null,both={}) {
  const elements = {}, get = id=>elements[id]??=new Element();
  const writes=[], requests=[], downloads=[], confirmations=[];
  const port={state:'connected',manufacturer:'Yamaha',name:label,open:async()=>{},...both};
  let receive, change;
  const source={...port,id:'in',addEventListener:(_,fn)=>receive=fn,removeEventListener:()=>receive=null};
  let first=0;
  const target={...port,id:'out',send:d=>{
    if(d[2]!==32){writes.push(d);return;}
    requests.push(d);
    if(first===writes.length)return;
    const frames=writes.slice(first); first=writes.length;
    const emit=data=>receive?.({currentTarget:source,data});
    if(target.respond)target.respond(frames,emit);
    else frames.forEach(emit);
  },...out};
  const access={inputs:new Map([['in',source]]),outputs:new Map([['out',target]]),
    addEventListener:(_,fn)=>change=fn,removeEventListener(){}};
  const ctx=vm.createContext({
    document:{getElementById:get,createElement:()=>new Element()},location:{hostname:'127.0.0.1',protocol:'http:'},
    navigator:{requestMIDIAccess:async()=>access},localStorage:{getItem:key=>key.includes('Ports')?saved:null,setItem(){}}});
  Object.assign(ctx,{window:ctx,Option:Element,addEventListener(){},Blob,ArrayBuffer,Uint8Array,URLSearchParams,
    confirm:text=>{confirmations.push(text);return true},
    crypto:{subtle:{digest:async(_,data)=>Buffer.from(hashes[data.byteLength]||'00','hex')}},
    setTimeout:(fn,ms)=>ms<10?setImmediate(fn):setTimeout(fn,ms),clearTimeout});
  for(const script of scripts)vm.runInContext(script,ctx);
  ctx.exportFile=blob=>downloads.push(blob);
  await get('midi-connect').onclick();
  const file=bytes=>({name:'test.syx',size:bytes.byteLength,arrayBuffer:async()=>bytes});
  await get('local-syx').onchange({target:{files:[file(local),file(new ArrayBuffer(8682))]}});
  ctx.addBridgeActions(get('sounds'),sound,44854,1);
  const panel=get('midi-panel');
  const button=name=>[panel,get('collection'),get('sounds')].flatMap(tree).find(e=>e.textContent===name);
  const sync=(fetch=async()=>remote)=>ctx.bridgeSyncM6(sound,44854,fetch);
  const trial=()=>ctx.bridgeTrialRuben({model:'MODX',id:93680},32,
    async()=>new ArrayBuffer(8682),async()=>new ArrayBuffer(14969));
  function reply(top,row,...body){block(top,row,0,...body)}
  function block(top,row,index,...body){
    const data=[13,top,row,index,0,...body];
    receive({currentTarget:source,timeStamp:ctx.mockTimestamp,data:Uint8Array.of(240,67,0,127,28,0,data.length,...data,
      -data.reduce((a,b)=>a+b)&127,247)});
  }
  async function capture(value){
    const pending=button('Read current sound').onclick();
    await tick();
    dump({reply,block},value);
    await pending;
  }
  return {listener:()=>receive,block,reply,ctx,get,button,source,target,access,change,writes,requests,downloads,confirmations,sync,trial,capture,
    stage:()=>ctx.bridgeStageLocalM6(local),audition:()=>button('Audition CFX + FM EP').onclick(),
    download:button('Download capture .syx'),status:()=>tree(panel).map(e=>e.textContent).join(' ')};
}
for(const [name,out] of Object.entries({
  asymmetric:{name:'MONTAGE M7 Port 1'},generic:{name:'MONTAGE M Port 1'},
  prefix:{name:'Other '+label},manufacturer:{manufacturer:'Other'},wrongPort:{name:'MONTAGE M6 Port 2'}
})) test('reject '+name+' on all paths',async()=>{
  const m=await setup(out);
  await m.stage();await m.audition();await m.sync();await m.trial();
  assert.match(m.status(),/exactly one MONTAGE M/);
  assert.equal(m.writes.length+m.requests.length+m.confirmations.length,0);
});
test('remembered selection cannot bypass ambiguous ports',async()=>{
  const saved=id=>({name:label,manufacturer:'Yamaha',id});
  const m=await setup({},JSON.stringify({version:1,enabled:true,input:saved('in'),output:saved('out')}));
  await m.stage();
  for(const ports of [m.access.inputs,m.access.outputs]){
    ports.set('extra',{...m.source,id:'extra'});m.change();
    assert.equal(m.get('midi-in').value,'in');
    assert(m.button('Audition CFX + FM EP').disabled);
    await m.sync();await m.trial();await m.audition();
    ports.delete('extra');m.change();
    assert(!m.button('Audition CFX + FM EP').disabled);
  }
  assert.equal(m.confirmations.length+m.writes.length,0);
});
test('cancel leaves prior read downloadable and locks Builder through confirmation',async()=>{
  const m=await setup();await m.capture(1);await m.stage();
  let answer;
  m.ctx.confirm=()=>new Promise(resolve=>answer=resolve);
  const pending=m.audition();
  for(const name of ['Check & Sync','Sound Designer'])
    assert(m.button(name).disabled,name);
  assert.equal(await m.sync(),false);
  assert.match(await m.trial(),/busy/);
  answer(false);await pending;
  assert.match(m.status(),/cancelled/);
  assert(!m.download.disabled);assert(!m.button('Check & Sync').disabled);
  assert.equal(m.writes.length,0);
});
test('only a fresh completed read unlocks download after native send',async()=>{
  const m=await setup();await m.capture(1);await m.stage();
  m.target.respond=(frames,emit)=>{emit(frames[0]);emit(frames[0])};
  await m.audition();
  assert.equal(m.writes.length,429);
  assert.match(m.status(),/Read current sound → wait for read complete → Download capture .syx/);
  assert(m.download.disabled);m.download.onclick();assert.equal(m.downloads.length,0);
  const listen=m.button('Start capture');await listen.onclick();await listen.onclick();
  assert(m.download.disabled);
  await m.capture(2);assert(m.download.disabled); // wrong inventory for this failed transfer
  const retry=m.button('Read current sound').onclick();await tick();
  for(const data of m.writes)m.listener()({currentTarget:m.source,data});
  await retry;assert(!m.download.disabled);m.download.onclick();
  assert.deepEqual(await m.downloads[0].arrayBuffer(),local);
  assert.match(m.status(),/Read complete/);
});
test('mid-send removal stops at first packet and prevents stale export',async()=>{
  const m=await setup();await m.capture(1);
  m.target.send=d=>{m.writes.push(d);m.access.outputs.clear();m.change()};
  await m.sync();
  assert.equal(m.writes.length,1);assert(m.download.disabled);
  assert.match(m.status(),/Stopped after 1 packets/);
  assert(!m.ctx.bridgeMidiBusy());
});
test('one public confirmation and transfer, no progress clobber or capture overlap',async()=>{
  const m=await setup();let release;
  const pending=m.sync(()=>new Promise(resolve=>release=resolve));await tick();
  const before=m.status();
  await m.sync();await m.trial();await m.stage();await m.button('Start capture').onclick();
  assert.equal(m.status(),before);
  release(remote);await pending;
  assert.equal(m.confirmations.length,1);assert.match(m.confirmations[0],/temporary sound/);
  assert.equal(m.writes.length,235);
  const listen=m.button('Start capture');await listen.onclick();
  await m.stage();await m.sync();assert(m.button('Audition NL2 Voice'));
  assert(m.button('Check & Sync').disabled);await listen.onclick();
  assert.equal(m.confirmations.length,1);
});
for(const mode of ['failure','selection','hotplug','replacement'])test('transactional staging on '+mode,async()=>{
  const m=await setup();await m.stage();
  await m.sync(async()=>{
    if(mode==='failure')throw Error('fetch failed');
    if(mode==='selection')m.get('midi-out').onchange();
    if(mode==='hotplug'){
      m.access.inputs.set('extra',{...m.source,id:'extra'});m.change();
      m.access.inputs.delete('extra');m.change();
    }
    if(mode==='replacement')m.access.outputs.set('out',{...m.target});
    return remote;
  });
  assert(!m.ctx.bridgeMidiBusy());assert.equal(m.writes.length,0);
  assert.doesNotMatch(m.status(),/Checking the exact/);
  assert.match(m.status(),/No sound sent/);
  assert(!m.button('Audition CFX + FM EP').disabled);
});

test('late public response cannot replace the next operation after a port change',async()=>{
  const m=await setup();let release;
  const pending=m.sync(()=>new Promise(resolve=>release=resolve));await tick();
  m.get('midi-in').onchange();await tick();
  assert(!m.ctx.bridgeMidiBusy());
  assert.doesNotMatch(m.status(),/Checking the exact/);
  await m.stage();release(remote);await pending;await tick();
  assert(m.button('Audition CFX + FM EP'));
  assert.equal(m.writes.length,0);
});
test('changed pair while opening the output prevents the first write',async()=>{
  const m=await setup();await m.capture(1);await m.stage();
  m.target.open=async()=>{m.target.name='MONTAGE M7 Port 1'};
  await m.audition();
  assert.equal(m.writes.length,0);
  assert(m.download.disabled); // a changed pair revokes provenance even before writing
});

test('public Sync never falls back to the previous local file',async()=>{
  const m=await setup();await m.stage();
  assert.equal(await m.sync(null),false);
  assert.equal(await m.sync(async()=>local),false);
  assert.equal(m.writes.length,0);
  assert(m.button('Audition CFX + FM EP'));
});
test('declined public Sync checks first and retains the previous capture',async()=>{
  const m=await setup();await m.capture(1);await m.stage();
  m.ctx.confirm=()=>false;
  let checked=false;
  await m.sync(()=>{assert.equal(m.confirmations.length,0);checked=true;return remote});
  assert(checked);
  assert.match(m.status(),/cancelled/);
  assert(!m.download.disabled);
  assert.equal(m.writes.length,0);
  assert(m.button('Audition CFX + FM EP'));
});

function dump(m,value=7) {
  m.reply(4,4);commonAndPart(m,value);m.reply(5,4);
}
function commonAndPart(m,value){
  const add=(top,row,index,size)=>m.block(top,row,index,...Array(size).fill(value));
  const family=(top,row,count,size)=>{for(let i=0;i<count;i++)add(top,row,i,size)};
  add(6,0,0,20);add(0,0,127,6);
  [20,29,86,86,52,52,14,52,52,68,34,52,12,90,42,14].forEach((n,i)=>{if(i&&i!==9)add(6,0,i,n)});
  add(6,0,18,20);family(6,1,8,102);family(6,2,8,19);
  [20,81,94,62,52,52,100,68,26,64].forEach((n,i)=>add(16,0,i,n));
  for(const top of [6,16]){
    family(top,3,8,top===6?44:80);family(top,4,8,16);family(top,5,32,18);
    for(let i=0;i<64;i+=16){
      add(top,6,i,4);add(top,7,i,20);
      for(let j=0;j<8;j++)add(top,8,i+j,102);
    }
  }
}
test('unsolicited dump during open and queued older events cannot unlock post-write capture',async()=>{
  const m=await setup();await m.sync();
  m.ctx.performance={now:()=>100};
  let release;
  m.target.open=()=>new Promise(resolve=>release=resolve);
  const pending=m.button('Read current sound').onclick();await tick();
  dump(m);release();await tick();
  assert.equal(m.requests.length,2); // automatic then manual
  m.ctx.mockTimestamp=99;dump(m);
  assert(m.download.disabled);assert(m.ctx.bridgeMidiBusy());
  m.ctx.mockTimestamp=101;dump(m,8);await pending;
  m.download.onclick();
  assert.equal(new Uint8Array(await m.downloads[0].arrayBuffer())[26],8);
});
for(const fail of [false,true])test('synchronous read reply, send throws = '+fail,async()=>{
  const m=await setup();await m.capture(1);
  m.target.send=()=>{dump(m);if(fail)throw Error('send failed')};
  await m.button('Read current sound').onclick();
  assert.equal(m.download.disabled,fail);m.download.onclick();
  assert.equal(m.downloads.length,fail?0:1);
});
for(const both of [{name:'Other '+label},{manufacturer:'Other'},{name:label+' extra'}])
  test('reject matching unsupported pair '+JSON.stringify(both),async()=>{
    const m=await setup({},null,both);
    for(const [side,id] of [['midi-in','in'],['midi-out','out']]){
      m.get(side).value=id;m.get(side).onchange();
    }
    await m.button('Read current sound').onclick();await m.sync();await m.trial();
    assert.equal(m.requests.length+m.writes.length+m.confirmations.length,0);
  });
for(const name of ['MONTAGE M MIDI Port 1','Yamaha MONTAGE M6 Port 1','MONTAGE M8x-1','MONTAGE M7 1'])
  test('confirm exact destination '+name,async()=>{
    const m=await setup({},null,{name,manufacturer:name.includes('8x')?'':'YAMAHA Corporation'});
    await m.sync();
    assert.equal(m.writes.length,235);
    assert(m.confirmations[0].includes(name));
    if(m.target.manufacturer)assert(m.confirmations[0].includes(m.target.manufacturer));
  });
test('remembered replacement cannot inherit previous read',async()=>{
  const m=await setup();await m.capture(1);
  for(const [ports,port] of [[m.access.inputs,m.source],[m.access.outputs,m.target]]){
    ports.clear();ports.set('new'+port.id,{...port,id:'new'+port.id});
  }
  m.change();assert.equal(m.get('midi-out').value,'newout');
  m.download.onclick();assert.equal(m.downloads.length,0);assert(m.download.disabled);
  assert.doesNotMatch(m.status(),/Read complete/);
});
test('late legacy result after disconnect cannot advance or unlock later Sync',async()=>{
  const m=await setup();let release,finish,forgeCalls=0;
  const pending=m.ctx.bridgeTrialRuben({model:'MODX'},null,
    ()=>new Promise(resolve=>release=resolve),()=>{forgeCalls++});
  await tick();m.get('midi-disconnect').onclick();await tick();
  assert(!m.ctx.bridgeMidiBusy());await pending;
  await m.get('midi-connect').onclick();
  const newer=m.sync(()=>new Promise(resolve=>finish=resolve));await tick();
  const status=m.status();release(new ArrayBuffer(8682));await tick();
  assert.equal(forgeCalls,0);assert.equal(m.status(),status);assert(m.ctx.bridgeMidiBusy());
  finish(remote);await newer;assert.equal(m.writes.length,235);
});
test('legacy preparation timeout clears lock even without a port event',async()=>{
  const m=await setup();
  m.ctx.setTimeout=fn=>setImmediate(fn);
  const job=m.ctx.bridgeTrialRuben({model:'MODX'},null,async()=>new ArrayBuffer(8682),
    ()=>new Promise(()=>{}));
  await tick();await tick();
  assert(!m.ctx.bridgeMidiBusy());assert.match(await job,/timed out/);
  assert.equal(m.writes.length+m.requests.length,0);
});
test('passive capture cannot follow a swapped output',async()=>{
  const m=await setup();
  const listen=m.button('Start capture');await listen.onclick();
  dump(m);assert(!m.download.disabled);
  m.access.outputs.set('out',{...m.target});
  m.download.onclick();assert.equal(m.downloads.length,0);assert(m.download.disabled);
});
test('pinned legacy confirmation includes the exact selected destination',async()=>{
  const m=await setup();
  m.ctx.confirm=text=>{m.confirmations.push(text);return false};
  await m.ctx.bridgeTrialRuben({model:'MODX',id:93680},32,
    async()=>new ArrayBuffer(8682),async()=>new ArrayBuffer(14969));
  assert(m.confirmations[0].includes(label+' (Yamaha)'));
  assert.equal(m.requests.length+m.writes.length,0);
});

const rowButton=(m,index=0)=>tree(m.get('collection').children[index]).find(e=>e.textContent==='Check & Sync');
const receipt=e=>tree(e).find(x=>x.textContent.startsWith('Download readback #'));
test('local row owns only its completed result, stale click cannot export another read',async()=>{
  const m=await setup();
  const row=m.get('collection').children[0];
  await rowButton(m).onclick();
  assert.equal(m.requests.length,1);
  assert(tree(row).some(e=>e.textContent.includes('429 / 429 exact blocks.')));
  const save=receipt(row);
  assert(!save.disabled);
  save.onclick();
  assert.deepEqual(await m.downloads[0].arrayBuffer(),local);
  assert(!receipt(m.get('sounds')));
  m.ctx.confirm=()=>false;
  await m.sync();
  assert(!save.disabled);save.onclick();assert.equal(m.downloads.length,2);
  m.ctx.confirm=()=>true;
  await m.sync();
  assert(!receipt(row));save.onclick();assert.equal(m.downloads.length,2);
  m.download.onclick();assert.deepEqual(await m.downloads[2].arrayBuffer(),remote);
});
test('detached public row cannot proceed after checking',async()=>{
  const m=await setup();
  const row=m.get('sounds');
  m.ctx.request=async()=>({arrayBuffer:async()=>{row.isConnected=false;return remote}});
  await tree(row).find(x=>x.textContent==='Check & Sync').onclick();
  assert.equal(m.writes.length+m.confirmations.length+m.requests.length,0);
  assert.match(m.status(),/selected row changed/);
});
test('public result and download are scoped to the active device, not the local row',async()=>{
  const m=await setup();
  const row=m.get('sounds');
  m.ctx.request=async()=>({arrayBuffer:async()=>remote});
  await tree(row).find(x=>x.textContent==='Check & Sync').onclick();
  const save=receipt(row);assert(save);assert(!receipt(m.get('collection')));
  m.access.inputs.set('in',{...m.source});m.change();save.onclick();
  assert(!receipt(row));assert.equal(m.downloads.length,0);assert(m.download.disabled);
});
test('no ports still checks reviewed local data, no prompt or write',async()=>{
  const m=await setup();m.get('midi-disconnect').onclick();
  await rowButton(m).onclick();
  assert.match(m.status(),/Verified native capture: CFX/);
  assert(!m.button('Open MIDI settings').hidden);
  await m.trial();assert.match(m.status(),/Checked MODX conversion/);
  assert.equal(m.confirmations.length+m.requests.length+m.writes.length,0);
});
test('unknown local size has explicit reason and no transfer control',async()=>{
  const m=await setup();
  await m.get('local-syx').onchange({target:{files:[{name:'unknown.syx',size:99,arrayBuffer:async()=>new ArrayBuffer(99)}]}});
  const row=m.get('collection').children.at(-1);
  assert(tree(row).some(e=>e.textContent.includes('Sync unavailable: file size')));
  assert(!tree(row).some(e=>e.textContent==='Check & Sync'));
});
test('invalid pinned source and public native mismatch reject before consent',async()=>{
  const m=await setup();
  m.ctx.crypto.subtle.digest=async()=>new Uint8Array(32);
  await m.trial();await m.sync();await rowButton(m).onclick();
  assert.equal(m.writes.length+m.requests.length+m.confirmations.length,0);
});
test('readback reports missing, changed and additional addresses without claiming exact recall',async()=>{
  const m=await setup();
  m.target.respond=(frames,emit)=>{
    frames.forEach((f,i)=>{
      if(i===2)return;
      if(i===3){f=f.slice();f[12]++;f[f.length-2]=(f.at(-2)-1)&127}
      if(i===4)m.reply(7,1,9);
      emit(f);
    });
  };
  assert.equal(await m.sync(),false);
  assert.match(m.status(),/Missing 1, changed 1, additional 1.*Recall unverified/);
  assert(m.download.disabled);m.download.onclick();assert.equal(m.downloads.length,0);
});
for(const mode of ['changed','additional','wrong size'])test('diagnostic reply: '+mode,async()=>{
  const m=await setup();
  m.target.respond=(frames,emit)=>{
    for(const [i,f] of frames.entries()){
      if(i===2 && mode==='additional')m.reply(7,1,9);
      if(i===2 && mode==='wrong size'){m.block(6,0,1,9);continue}
      if(i===2 && mode==='changed'){
        const edited=f.slice();edited[12]++;edited[edited.length-2]=(edited.at(-2)-1)&127;
        emit(edited);continue;
      }
      emit(f);
    }
  };
  await rowButton(m).onclick();
  assert.match(m.status(),/Recall unverified/);
  assert.match(m.status(),mode==='additional'?/Missing 0, changed 0, additional 1/:/Missing 0, changed 1, additional 0/);
  assert.equal(m.download.disabled,mode==='wrong size');
  assert.equal(!!receipt(m.get('collection')),mode!=='wrong size');
  m.download.onclick();assert.equal(m.downloads.length,mode==='wrong size'?0:1);
});
for(const passive of [false,true])test('reject standalone name-only envelope, passive = '+passive,async()=>{
  const m=await setup();
  const pending=m.button(passive?'Start capture':'Read current sound').onclick();
  await tick();m.reply(4,4);m.reply(6,0,...Array(20).fill(0));m.reply(5,4);await pending;
  assert(m.download.disabled);assert.match(m.status(),/Incomplete Performance/);
});
for(const mode of ['timeout','disconnect','checksum','duplicate','throw'])test('no stale or partial download after '+mode,async()=>{
  const m=await setup();await m.capture(1);
  m.ctx.setTimeout=(fn,ms)=>ms===10000?setImmediate(fn):ms<10?setImmediate(fn):setTimeout(fn,ms);
  m.target.respond=(frames,emit)=>{
    emit(frames[0]);
    if(mode==='disconnect'){m.access.outputs.clear();m.change()}
    if(mode==='checksum'){const f=frames[1].slice();f[12]^=1;emit(f)}
    if(mode==='duplicate'){emit(frames[1]);emit(frames[1]);emit(frames.at(-1))}
    if(mode==='throw'){frames.slice(1).forEach(emit);throw Error('request failed')}
  };
  await rowButton(m).onclick();
  assert.equal(m.writes.length,429);assert.equal(m.requests.length,2);
  assert.match(m.status(),/readback could not be verified/);
  assert(!m.ctx.bridgeMidiBusy());assert(m.download.disabled);
  m.download.onclick();assert.equal(m.downloads.length,0);assert(!receipt(m.get('collection')));
});
test('late native fetch after timeout never stages, confirms or writes',async()=>{
  const m=await setup();await m.stage();
  let release;
  m.ctx.setTimeout=fn=>setImmediate(fn);
  await m.sync(()=>new Promise(resolve=>release=resolve));
  release(remote);await tick();await tick();
  assert(m.button('Audition CFX + FM EP'));assert.match(m.status(),/timed out/);
  assert.equal(m.confirmations.length+m.writes.length,0);
});
test('expired timer and queued listener cannot interrupt a fresh read',async()=>{
  const m=await setup(), timers=[];
  m.ctx.setTimeout=(fn,ms)=>{assert.equal(ms,10000);timers.push(fn)};
  const read=m.button('Read current sound');
  const first=read.onclick();await tick();
  const stale=m.listener();
  timers[0]();await first;
  assert(m.download.disabled);
  const second=read.onclick();await tick();
  m.reply(4,4);timers[0]();
  stale({currentTarget:m.source,data:Uint8Array.of(240,67)});
  commonAndPart(m,5);m.reply(5,4);await second;
  assert(!m.download.disabled);assert.match(m.status(),/Read complete: 221/);
});
test('Port 4 beside Port 1 never receives a request or write',async()=>{
  const m=await setup();
  const extra={id:'esp',state:'connected',manufacturer:'Yamaha',name:'MONTAGE M6 Port 4',
    open:()=>assert.fail('opened Port 4'),send:()=>assert.fail('sent to Port 4')};
  m.access.inputs.set('esp',extra);m.access.outputs.set('esp',extra);m.change();
  assert.equal(await m.sync(),true);
  assert.equal(m.requests.length,1);assert.equal(m.writes.length,235);
});
test('pinned Forge tamper fails before even the initial read',async()=>{
  const m=await setup(), digest=m.ctx.crypto.subtle.digest;
  m.ctx.crypto.subtle.digest=(alg,d)=>d.byteLength===14969?new Uint8Array(32):digest(alg,d);
  await m.trial();
  assert.match(m.status(),/pinned Forge fingerprint/);
  assert.equal(m.requests.length+m.confirmations.length+m.writes.length,0);
});
for(const passive of [false,true]){
  for(const [name,top,size] of [['AWM2',0x21,43],['FM-X',0x36,82],['AN-X',0x4f,110]]){
    test(name+' requires its own Part Common group, passive = '+passive,async()=>{
      const m=await setup();
      const pending=m.button(passive?'Start capture':'Read current sound').onclick();
      await tick();m.reply(4,4);commonAndPart(m,1);
      m.reply(top,0,...Array(size).fill(0));m.reply(5,4);await pending;
      assert.match(m.status(),/Incomplete Performance/);
      assert(m.download.disabled);m.download.onclick();
      assert.equal(m.downloads.length+m.writes.length,0);
    });
  }
  for(const mode of ['missing','wrong size']){
    test('Part Common block '+mode+', passive = '+passive,async()=>{
      const m=await setup();
      const pending=m.button(passive?'Start capture':'Read current sound').onclick();
      await tick();m.reply(4,4);
      commonAndPart({block:(top,row,i,...data)=>{
        if(top===16 && row===8 && i===55){
          if(mode==='missing')return;
          data.pop();
        }
        m.block(top,row,i,...data);
      }},1);
      m.reply(0x30,0,...Array(82).fill(0));m.reply(5,4);await pending;
      assert.match(m.status(),/Incomplete Performance/);
      assert(m.download.disabled);m.download.onclick();
      assert.equal(m.downloads.length+m.writes.length,0);
    });
  }
}

// Arbitrary synthetic blocks, not an inventory or reconstruction of the M6 capture.
// The two known digest returns model gate decisions only.
const relayPin='c3b4a81dc1d275df2e27409762a496b6fc9ee1f3e977519abcae5dc9ecebff12';
const relayLabel="Velvet Relay EP (Classic 80's DX7 EP draft)";
function relayStream(count=241,title="Classic 80's DX7 EP") {
  const data=new Uint8Array(stream(15942,count));
  const start=data.indexOf(247)+1, sum=data.indexOf(247,start)-1;
  data.set(Buffer.from(title),start+12);
  data[start+31]=0;
  data[sum]=-data.slice(start+7,sum).reduce((a,b)=>a+b,0)&127;
  return data.buffer;
}
async function relayRow(m,bytes,pin=relayPin) {
  m.ctx.crypto.subtle.digest=async()=>Buffer.from(pin,'hex');
  const file={name:'untrusted.syx',size:bytes.byteLength,arrayBuffer:async()=>bytes};
  await m.get('local-syx').onchange({target:{files:[file]}});
  const row=m.get('collection').children.at(-1);
  assert(tree(row).some(e=>e.textContent==='untrusted.syx'));
  return tree(row).find(e=>e.textContent==='Check & Sync');
}
test('Velvet Relay row confirms distinct draft, sends only input packets then reads fresh',async()=>{
  const m=await setup(), data=relayStream();
  const button=await relayRow(m,data);
  assert.equal(m.confirmations.length+m.writes.length+m.requests.length,0);
  await button.onclick();
  assert.equal(m.confirmations.length,1);
  assert(m.confirmations[0].includes(relayLabel+' to '+label+' (Yamaha)'));
  assert.match(m.confirmations[0],/will not Store/);
  assert.equal(m.writes.length,241);
  assert.deepEqual(Buffer.concat(m.writes),Buffer.from(data));
  assert.equal(m.requests.length,1);
  const row=m.get('collection').children.at(-1);
  assert(tree(row).some(e=>e.textContent.includes('241 / 241 exact blocks.')));
  assert(!receipt(row).disabled);
});
for(const [reason,bytes,pin,expected] of [
  ['factory',relayStream(),'4fed25b9643a690a49b51a1e22e57a2f6a35a6a8d22c209f8cb60f23089d6a9a',/differs/],
  ['unlisted',relayStream(),relayPin.slice(0,-1)+'3',/differs/],
  ['wrong name',relayStream(241,"Classic 80s DX7 EP!"),relayPin,/Performance name/],
  ['wrong count',relayStream(240),relayPin,/packet count/],
  ['bad checksum',(()=>{const x=relayStream();new Uint8Array(x)[60]^=1;return x})(),relayPin,/bulk packet/]
]) test('Velvet Relay refuses '+reason+' before consent',async()=>{
  const m=await setup();
  await (await relayRow(m,bytes,pin)).onclick();
  assert.match(m.status(),expected);
  assert.equal(m.confirmations.length+m.writes.length+m.requests.length,0);
  assert(m.button('Audition captured sound').disabled);
});
test('Velvet Relay length mismatch and same-size edit without digest stand-in',async()=>{
  const m=await setup(), bytes=relayStream();
  m.ctx.crypto=require('node:crypto').webcrypto;
  assert(!m.ctx.bridgeCanStageLocalM6(bytes.slice(1)));
  new Uint8Array(bytes)[60]^=1;
  await m.ctx.bridgeSyncLocalM6(bytes);
  assert.match(m.status(),/differs/);
  assert.equal(m.confirmations.length+m.writes.length+m.requests.length,0);
});
test('Velvet Relay Settings decline and stale approval after port replacement cannot send',async()=>{
  const m=await setup();
  m.ctx.crypto.subtle.digest=async()=>Buffer.from(relayPin,'hex');
  await m.ctx.bridgeStageLocalM6(relayStream());
  const audition=m.button('Audition '+relayLabel);
  m.ctx.confirm=()=>false;
  await audition.onclick();
  assert.match(m.status(),/cancelled/);
  let approve;
  m.ctx.confirm=()=>new Promise(resolve=>approve=resolve);
  const pending=audition.onclick();
  m.access.outputs.set('out',{...m.target});m.change();
  approve(true);await pending;
  assert.equal(m.writes.length+m.requests.length,0);
});
