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
  for(let i=0;i<count;i++) data.set([0xf0,0xf7],2*i);
  data[2*count-1]=0;
  data[size-1]=0xf7;
  return data.buffer;
}
const local = stream(29171,429), remote = stream(15419,235);
const hashes = {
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
  const target={...port,id:'out',send:d=>(d[2]===32?requests:writes).push(d),...out};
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
  const trial=()=>ctx.bridgeTrialRuben({model:'MODX'},null,()=>assert.fail('unexpected preflight'));
  function reply(top,row,...body){
    const data=[13,top,row,0,0,...body];
    receive({currentTarget:source,timeStamp:ctx.mockTimestamp,data:Uint8Array.of(240,67,0,127,28,0,data.length,...data,
      -data.reduce((a,b)=>a+b)&127,247)});
  }
  async function capture(value){
    const pending=button('Read current sound').onclick();
    await tick();
    reply(4,4);reply(6,0,value);reply(5,4);
    await pending;
  }
  return {reply,ctx,get,button,source,target,access,change,writes,requests,downloads,confirmations,sync,trial,capture,
    stage:()=>button('Check native capture').onclick(),audition:()=>button('Audition CFX + FM EP').onclick(),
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
  for(const name of ['Sync','Check native capture','Sound Designer','Check & Sync (experimental)'])
    assert(m.button(name).disabled,name);
  assert.equal(await m.sync(),false);
  assert.match(await m.trial(),/busy/);
  answer(false);await pending;
  assert.match(m.status(),/cancelled/);
  assert(!m.download.disabled);assert(!m.button('Sync').disabled);
  assert.equal(m.writes.length,0);
});
test('only a fresh completed read unlocks download after native send',async()=>{
  const m=await setup();await m.capture(1);await m.stage();await m.audition();
  assert.equal(m.writes.length,429);
  assert.match(m.status(),/Read current sound → wait for read complete → Download capture .syx/);
  assert(m.download.disabled);m.download.onclick();assert.equal(m.downloads.length,0);
  const listen=m.button('Start capture');await listen.onclick();await listen.onclick();
  assert(m.download.disabled);
  await m.capture(2);assert(!m.download.disabled);m.download.onclick();
  assert.equal(new Uint8Array(await m.downloads[0].arrayBuffer())[26],2);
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
  assert(m.button('Sync').disabled);await listen.onclick();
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
  assert(!m.download.disabled);
});

test('public Sync never falls back to the previous local file',async()=>{
  const m=await setup();await m.stage();
  assert.equal(await m.sync(null),false);
  assert.equal(await m.sync(async()=>local),false);
  assert.equal(m.writes.length,0);
  assert(m.button('Audition CFX + FM EP'));
});
test('declined public Sync does not fetch or discard the previous capture',async()=>{
  const m=await setup();await m.capture(1);await m.stage();
  m.ctx.confirm=()=>false;
  await m.sync(()=>assert.fail('fetch after cancel'));
  assert.match(m.status(),/cancelled/);
  assert(!m.download.disabled);
  assert.equal(m.writes.length,0);
  assert(m.button('Audition CFX + FM EP'));
});

function dump(m,value=7) {
  m.reply(4,4);m.reply(6,0,value);m.reply(5,4);
}
test('unsolicited dump during open and queued older events cannot unlock post-write capture',async()=>{
  const m=await setup();await m.sync();
  m.ctx.performance={now:()=>100};
  let release;
  m.target.open=()=>new Promise(resolve=>release=resolve);
  const pending=m.button('Read current sound').onclick();await tick();
  dump(m);release();await tick();
  assert.equal(m.requests.length,1);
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
  dump(m);await listen.onclick();assert(!m.download.disabled);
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
