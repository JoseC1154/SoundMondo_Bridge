// FILE: test_sample_validation.cjs
// Real local handlers and worker in a simulated DOM. No external recordings.
'use strict';
const test=require('node:test'), assert=require('node:assert/strict');
const fs=require('node:fs'), {crc32}=require('node:zlib');
const hash=b=>require('node:crypto').createHash('sha256').update(b).digest('hex');
const text=name=>fs.readFileSync(name,'utf8');
const src=text('test_conversion_plan.cjs'), pack=text('test_project_zip.cjs');
const zip=Function('crc32',pack.slice(pack.indexOf('function zip('),pack.indexOf('const entries=unpack'))+';return zip;')(crc32);
const click={isTrusted:true};
// Only intercept the test harness's Worker boundary. Use controllable timers.
const setup=Function('require','fault',src.slice(0,src.indexOf('for(const [bits,ch,rate,fit]'))
  .replace('const self={postMessage:data=>delivered=this.onmessage({data})};',[
    'fault.seen++; fault.last=data;',
    'if (fault.mode==="fail") return this.onerror();',
    'if (fault.mode==="delay") {fault.late=()=>this.onmessage({data:{error:"STALE"}});return;}',
    'const self={postMessage:reply=>{',
    ' if(fault.mutate) fault.mutate(reply);',
    ' if(fault.mode==="old") delete reply.protocol;',
    ' if(fault.mode==="build") reply.analyzer="note-1";',
    ' if(fault.mode==="protocol") reply.protocol="sk-note/999";',
    ' if(fault.mode==="stale") reply.requestId="previous";',
    ' if(fault.mode==="bad") delete reply.sample;',
    ' if(fault.mode==="bytes") new Uint8Array(reply.original)[44]^=1;',
    ' if(fault.mode==="error") reply={...reply,sample:null,original:null,error:"/private/hidden"};',
    ' delivered=this.onmessage({data:reply});}};'
  ].join('\n')).replace('setTimeout:(f,t)=>setTimeout(f,t).unref()',
    'setTimeout:(f,t)=>t===15000?(fault.expire=f,0):setTimeout(f,t).unref()')+
  ';return {lab,note};');
const create=fault=>setup(require,fault).lab();
const wav=async(v=80)=>Buffer.from(await setup(require,{}).note(60,v,16,1,44100).arrayBuffer());
const json=obj=>Buffer.from(JSON.stringify(obj,null,2)+'\n');
function fixture(bytes,v=80,patch={}){
  const name='SK60v'+v+'.wav';
  const row={root:60,velocity:v,notes:[55,66],velocities:v===80?[61,100]:[101,127],
    name,sha256:hash(bytes),bytes:bytes.length,encoding:'PCM16',rate:44100,channels:1,
    frames:44100,pitch_hint_hz:261.63,rights:'user-declared',source:'whole-selected-wav',
    processing_history:null,...patch};
  const body={schema:'sk-session-map/1',abstract_only:true,library_files:[],slots:[row]};
  const doc=json({...body,metadata_sha256:hash(json(body))});
  return (el,zipped=true,chosen=bytes,filename=name)=>{
    const data=zipped?zip([[name,chosen],['Project.json',doc]]):doc;
    el('json').files=[new File([data],zipped?'map.zip':'map.json')];
    el('json').onchange();
    el('wavs').files=zipped?[]:[new File([chosen],filename)];
    el('consent').checked=true;el('consent').onchange();
    return el('resume').onclick(click);
  };
}
const status=el=>el('progress').textContent;
test('visible labels are independent of startup, current protocol and inspector legacy rejection',async()=>{
  const html=text('index.html');
  assert.match(html,/id="lab-validation" role="status" aria-atomic="true"/);
  assert.match(html,/id="lab-progress" aria-atomic="true"/);
  const f={seen:0}, {el,wait}=create(f);
  assert.match(el('validation').textContent,/Sample UI map-3.*unknown/);
  el('rights').checked=true;el('file').files=[new File([await wav()],'t.wav')];el('root').value='60';
  el('run').onclick();await wait();
  assert.match(el('validation').textContent,/note-2.*sk-note\/1 compatible.*Git revision unknown/);
  const first=f.last.requestId;
  f.mode='old';el('run').onclick();await wait();
  assert.notEqual(first,f.last.requestId);
  assert.match(el('report').textContent,/protocol mismatch.*reload/);
  assert.equal(el('assign').disabled,true);
});
test('declared cells survive renaming, both flows report specific level, pitch, format and digest errors',async()=>{
  const f={seen:0}, {el}=create(f);
  const valid=await wav(), silent=Buffer.from(valid),rail=Buffer.from(valid),bad=Buffer.from(valid);
  silent.fill(0,44);rail.writeInt16LE(-32768,44);bad[0]^=1;
  const mixed=Buffer.from(valid);
  for(let i=44;i<mixed.length;i+=2) mixed.writeInt16LE(i%4?1500:-1500,i);
  for(const [b,v,msg] of [[silent,80,/Silent/],[rail,120,/clipping/],[bad,80,/Invalid WAV/],[mixed,120,/reliable pitch/]]){
    await fixture(b,v)(el);
    assert.ok(status(el).includes('SK60v'+v+'.wav · MIDI 60, velocity '+v),status(el));
    assert.match(status(el),msg);
    assert.match(status(el),/Map unchanged/);
  }
  await fixture(silent)(el,false,silent,'<i>renamed</i>.wav');
  assert.doesNotMatch(status(el),/<i>renamed/);
  await fixture(silent)(el,false,silent,'<img onerror=x>.wav');
  assert.match(status(el),/<img onerror=x>.wav · MIDI 60, velocity 80.*Silent/);
  assert.equal(el('progress').innerHTML,undefined);
  await fixture(silent)(el,false,silent,'/private/user/t.wav');
  assert.doesNotMatch(status(el),/private|user/);
  const count=f.seen;
  await fixture(valid)(el,true,rail);
  assert.match(status(el),/SK60v80.wav.*Expected by name.*MIDI 60.*velocity 80.*hash mismatch/);
  assert.equal(f.seen,count);
  await fixture(valid,80,{frames:44099})(el);
  assert.match(status(el),/MIDI 60.*format or measurements/);
});
test('reject incompatible, unavailable, stale and substituted replies while retaining current map',async()=>{
  const f={seen:0},{el,downloads}=create(f);
  const b=await wav(),open=fixture(b);
  await open(el);
  assert.match(status(el),/Reopened 1/,status(el));
  const save=async()=>{await el('export').onclick(click);return downloads.pop().text();};
  const prior=await save();
  for(const [mode,msg] of Object.entries({old:/protocol mismatch/,build:/version or protocol/,
    protocol:/protocol mismatch/,stale:/Stale analyzer/,fail:/unavailable/,bad:/Incomplete analyzer/,
    bytes:/hash changed/,error:/Analyzer failed/})){
    f.mode=mode;await open(el);
    assert.match(status(el),msg);
    assert.match(status(el),/SK60v80.wav.*MIDI 60, velocity 80.*Map unchanged/);
    assert.doesNotMatch(status(el),/hidden|private/);
    assert.equal(await save(),prior);
  }
});
test('timeout and revoked approval ignore late responses',async()=>{
  const f={mode:'delay',seen:0},{el}=create(f),open=fixture(await wav());
  for(const cancel of [false,true]){
    f.late=null;
    const pending=open(el);
    for(let i=0;!f.late && i<100;i++) await new Promise(r=>setTimeout(r,5));
    assert.ok(f.late);
    if(cancel){el('consent').checked=false;el('consent').onchange();}
    else f.expire();
    await pending;
    assert.match(status(el),cancel?/Cancelled/:/SK60v80.wav.*timed out/);
    const before=[status(el),el('validation').textContent];
    f.late();
    assert.deepEqual([status(el),el('validation').textContent],before);
    assert.equal(el('export').disabled,true);
  }
});
test('worker rejects an unknown protocol before reading and keeps offline replies unversioned',async()=>{
  let reply;
  const self={postMessage:data=>reply=data};
  Function('self',text('reference_worker.js'))(self);
  await self.onmessage({data:{sampleNote:true,protocol:'unexpected',requestId:'test'}});
  assert.deepEqual(reply,{requestId:'test',protocol:'sk-note/1',analyzer:'note-2',error:'Incompatible sample protocol.'});
  await self.onmessage({data:{sampleNote:true,file:new File([await wav()],'control.wav')}});
  assert.ok(reply.sample.hz>260);
  for (const key of ['protocol','analyzer','requestId']) assert.ok(!(key in reply));
});

async function manual(session,b) {
  const {el,wait}=session;
  el('rights').checked=true;
  el('file').files=[new File([b],'check.wav')];
  el('root').value='60';
  el('run').onclick();
  await wait();
  for(let i=0;i<100 && el('report').textContent==='Checking samples…';i++)
    await new Promise(r=>setTimeout(r,5));
  el('grid').children.filter(e=>e.onclick)[4].onclick();
  el('attest').checked=true;el('attest').onchange();
  return el('report').textContent;
}
test('contradictory facts never replace a map via ZIP, separate picker or manual assignment',async()=>{
  const f={seen:0},session=create(f),{el,downloads}=session,b=await wav();
  const silent=Buffer.from(b);silent.fill(0,44);
  await fixture(await wav(120),120)(el);
  assert.match(status(el),/Reopened 1/);
  const save=async()=>{await el('export').onclick(click);return downloads.pop().text();};
  const prior=await save();
  for (const [data,mutate] of [
    [silent,r=>{Object.assign(r.sample,{hz:261.63,rms:.12});delete r.review;}],
    [silent,r=>{Object.assign(r.sample,{hz:261.63,rms:.12,peak:.2});r.peaks.fill(.2);delete r.review;}],
    [b,r=>r.sample.rms=.12],
    [b,r=>r.sample.peak=.01],
    [b,r=>r.sample.rails=Infinity],
    [b,r=>r.sample.channels=2],
    [b,r=>r.sample.length++],
    [b,r=>r.sample.quietMarker={hz:261.63,contrastDb:52}],
    [b,r=>r.sample.markerHint={root:60}],
    [b,r=>r.sample.longAdvice={hz:261.63,first:0,end:Infinity,count:100}],
    [b,r=>r.review={hz:261.63,start:0,end:44100}],
    [b,r=>r.peaks[1]=NaN],
    [b,r=>r.peaks[1]=0],
    [b,r=>r.sample.approved=true]
  ]) {
    f.mutate=mutate;
    for(const zipped of [true,false]){
      await fixture(data)(el,zipped);
      assert.match(status(el),/MIDI 60, velocity 80.*Incomplete analyzer.*Map unchanged/,String(mutate));
    }
    assert.match(await manual(session,data),/Incomplete analyzer/,String(mutate));
    assert.equal(el('assign').disabled,true);
    el('assign').onclick(click);
    assert.equal(await save(),prior);
  }
});
test('genuine marked evidence, review-only contrast and active-window bounds',async()=>{
  const source=text('test_marked_crop.cjs');
  const take=Function('require',source.slice(0,source.indexOf('async function inspect'))+';return take;')(require);
  const f={seen:0},session=create(f),{el}=session;
  const marked=take(4),quiet=take(3,1,.012);
  assert.match(await manual(session,marked),/Diagnostic pitch hint/);
  assert.equal(el('assign').disabled,false);
  assert.match(await manual(session,quiet),/Manual review only.*Assignment blocked/);
  assert.equal(el('assign').disabled,true);
  for(const val of [41,139,Infinity,42.5,'50',null]){
    f.mutate=r=>r.sample.quietMarker.contrastDb=val;
    assert.match(await manual(session,quiet),/Incomplete analyzer/);
    assert.equal(el('assign').disabled,true);
  }
  for(const change of [{layout:'other'},{root:48},{strike:90},{strike:undefined}]){
    f.mutate=r=>Object.assign(r.sample.markerHint,change);
    assert.match(await manual(session,marked),/Incomplete analyzer/);
  }
  f.mutate=null;
  const long=Buffer.from(await setup(require,{}).note(60,80,16,1,44100,132300).arrayBuffer());
  assert.match(await manual(session,long),/overlapping windows/);
  f.mutate=r=>{r.sample.longAdvice.end--;};
  assert.match(await manual(session,long),/Incomplete analyzer/);
});
test('late manual byte check cannot override revocation or a newer analysis',async()=>{
  const f={seen:0},session=create(f),{el,wait}=session;
  const b=await wav(),file=new File([b],'late.wav');
  const real=file.arrayBuffer.bind(file);
  let release;
  file.arrayBuffer=()=>{file.arrayBuffer=real;return new Promise(resolve=>{release=resolve;});};
  el('rights').checked=true;el('file').files=[file];el('root').value='60';
  el('run').onclick();
  const old=wait();
  el('rights').checked=false;el('rights').onchange();
  f.mode='old';
  assert.match(await manual(session,b),/protocol mismatch/);
  const before=el('report').textContent;
  release(await real());await old;
  assert.equal(el('report').textContent,before);
  assert.equal(el('assign').disabled,true);
  f.mode=null;
  let replacement;
  f.mutate=r=>{replacement=r;};
  await manual(session,await wav(120));
  f.mutate=r=>Object.assign(r,replacement,{requestId:r.requestId});
  assert.match(await manual(session,b),/WAV bytes changed/);
  assert.equal(el('assign').disabled,true);
});
