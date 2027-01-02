// FILE: test_project_zip.cjs
// Simulated DOM with the real worker, original mathematical GC notes only.
'use strict';
const test=require('node:test'), assert=require('node:assert/strict'), fs=require('node:fs');
const {execFileSync}=require('node:child_process'), {crc32}=require('node:zlib');
const hash=b=>require('node:crypto').createHash('sha256').update(b).digest('hex');
const src=fs.readFileSync('test_conversion_plan.cjs','utf8');
const lab=Function('require','confirm',src.slice(0,src.indexOf('for(const [bits,ch,rate,fit]'))
  .replace('confirm:()=>true','confirm')+';return lab;');
const event={isTrusted:true};
const make=(confirm=()=>true)=>lab(require,confirm)();
const file=raw=>new File([raw],'private.ZIP');
const canonical=d=>Buffer.from(JSON.stringify(d,null,2)+'\n');

// Python HG packages fixed synthetic stereo PCM24 centers with its own writer.
const portable=execFileSync('python3',['-B','-c',[
  'import sys',
  'from experiments.sample_kitchen import print_map as m,test_print_map as t',
  'x=t.mono.fixture()',
  'files,rows={},[]',
  'for v,a,b in reversed(m.moss.STRIKES):',
  '    for root,l,h in m.moss.ROOTS:',
  '        i=m.gv.PROBES.index((root,v))*8*m.RATE+2*m.RATE-86',
  '        name=f"SK{root}v{v}.wav"',
  '        raw=files[name]=t.encode(x[i:i+m.TAKE],24)',
  '        rows.append(dict(root=root,velocity=v,notes=[l,h],velocities=[a,b],name=name,sha256=m.sha(raw),bytes=len(raw),encoding="PCM24",rate=m.RATE,channels=2,frames=m.TAKE))',
  'zipdata,missing=m.package(files,rows,{})',
  'assert not missing',
  'sys.stdout.buffer.write(zipdata)'
].join('\n')],{maxBuffer:4*1024*1024,timeout:60000});

function unpack(b) {
  const entries=[];
  for(let p=0;b.readUInt32LE(p)===0x04034b50;){
    const start=p+30+b.readUInt16LE(p+26), end=start+b.readUInt32LE(p+18);
    entries.push([b.toString('ascii',p+30,start),b.subarray(start,end)]);
    p=end;
  }
  return entries;
}
// Independent stored writer for valid-CRC attacks.
function zip(entries) {
  const body=[],dir=[];
  let offset=0;
  for(const [name,data] of entries){
    const path=Buffer.from(name), h=Buffer.alloc(30), c=Buffer.alloc(46);
    h.writeUInt32LE(0x04034b50);h[4]=20;h[12]=33;
    h.writeUInt32LE(crc32(data),14);h.writeUInt32LE(data.length,18);
    h.writeUInt32LE(data.length,22);h.writeUInt16LE(path.length,26);
    c.writeUInt32LE(0x02014b50);c[4]=20;h.copy(c,6,4);c.writeUInt32LE(offset,42);
    body.push(h,path,data);dir.push(c,path);offset+=30+path.length+data.length;
  }
  const e=Buffer.alloc(22), directory=Buffer.concat(dir);
  e.writeUInt32LE(0x06054b50);e.writeUInt16LE(entries.length,8);e.writeUInt16LE(entries.length,10);
  e.writeUInt32LE(directory.length,12);e.writeUInt32LE(offset,16);
  return Buffer.concat([...body,directory,e]);
}
const entries=unpack(portable), manifest=entries.at(-1)[1];
function project(rows){
  const {metadata_sha256,...body}=JSON.parse(manifest);
  body.slots=rows;
  return canonical({...body,metadata_sha256:hash(canonical(body))});
}
const record=JSON.parse(manifest).slots[0];
const partial=[entries[0],['Partial.json',project([record])]];
function choose(el,input){
  el('json').files=[input]; el('json').onchange();
  assert.equal(el('wavs').disabled,true);
  assert.equal(el('resume').disabled,true);
  el('consent').checked=true; el('consent').onchange();
  assert.equal(el('resume').disabled,false);
}
async function open(el,bytes){
  choose(el,file(bytes));await el('resume').onclick(event);
  return el('progress').textContent;
}
test('keyboard controls and portable HG → actual map → identical browser ZIP',async()=>{
  const html=fs.readFileSync('index.html','utf8');
  assert.match(html,/<label>Project ZIP or JSON<input id="lab-json" type="file" accept=".json,.zip" aria-describedby="lab-open-help">/);
  assert.match(html,/<button id="lab-resume" type="button" disabled aria-describedby="lab-validation">/);
  assert.match(html,/role="status" id="lab-progress"/);
  const {el,downloads}=make();
  assert.deepEqual(zip(entries),portable);
  assert.match(await open(el,portable),/Reopened 9/);
  assert.equal(downloads.length,0);
  await el('zip').onclick(event);
  assert.deepEqual(Buffer.from(await downloads.pop().arrayBuffer()),portable);
  assert.match(await open(el,zip(entries.filter(([n])=>!n.endsWith('.sfz')))),/Reopened 9/);
  assert.equal(el('wavs').disabled,false);
});
test('partial project, invalid replacement, declined replacement and separate picker',async()=>{
  let confirmations=0;
  const {el,downloads}=make(()=>{confirmations++;return false;});
  assert.match(await open(el,zip(partial)),/Reopened 1/);
  assert.equal(el('zip').disabled,true);
  assert.match(await open(el,zip([partial[0],['Project.json',partial[1][1]]])),/Cancelled/);
  assert.equal(confirmations,1);
  assert.match(await open(el,zip([...entries.slice(0,9),['SK_Nine.sfz',Buffer.from('<script>')],entries.at(-1)])),/unchanged/);
  assert.equal(confirmations,1);
  assert.equal(el('zip').disabled,true);
  await el('export').onclick(event);
  assert.deepEqual(Buffer.from(await downloads.pop().arrayBuffer()),partial[1][1]);
  el('json').files=[new File([manifest],'map.json')];el('json').onchange();
  assert.equal(el('wavs').disabled,false);
  assert.equal(el('consent').checked,false);
});
test('bad directory, CRC, sizes, encryption, compression, aliases, extras and unsafe names',async()=>{
  const {el,downloads}=make();
  const good=zip(partial), central=good.readUInt32LE(good.length-6);
  const invalid=[good.subarray(1),good.subarray(0,-1),Buffer.concat([good,Buffer.alloc(1)]),
    zip([partial[0]]),zip([partial[1]]),zip([...partial,partial[0]]),zip([...partial,partial[1]]),
    zip([...partial,['Project.json',partial[1][1]]]),zip([...partial,['SK_Nine.sfz',Buffer.from('x')]]),
    zip([partial[0],['Project.json',Buffer.alloc(32769)]]),zip([partial[0],['SK_Nine.json',partial[1][1]]])];
  for(const pos of [0,4,6,8,12,14,18,22,26,28,32,50,central,central+16,central+38,central+42,
    central+46,good.length-14,good.length-10,good.length-6,good.length-2]){
    const b=Buffer.from(good);b[pos]^=1;invalid.push(b);
  }
  const bomb=Buffer.from(good);bomb.writeUInt32LE(0xffffffff,22);bomb[8]=8;invalid.push(bomb);
  for(const n of ['../x.wav','/x.wav','C:\\x.wav','a/b.wav','SK48V120.WAV','SK48v120.wav\0','Review.json','x.txt'])
    invalid.push(zip([...partial,[n,Buffer.from('extra')]]));
  for(const b of invalid) assert.match(await open(el,b),/unchanged/);
  let read=false;
  choose(el,{name:'huge.zip',size:70*1024*1024,arrayBuffer(){read=true;}});
  await el('resume').onclick(event);
  assert.equal(read,false);assert.equal(el('export').disabled,true);assert.equal(downloads.length,0);
});
test('valid CRC cannot substitute sample, label, metadata, pitch, rails or rights',async()=>{
  const {el}=make();
  const changed=Buffer.from(partial[0][1]);changed[44]^=2;
  const rail=Buffer.from(changed);rail.writeIntLE(-8388608,44,3);
  const wrong=entries[1][1];
  const altered=[
    [['SK60v120.wav',partial[0][1]],partial[1]],
    [[record.name,changed],partial[1]],
    [partial[0],['Project.json',Buffer.from(partial[1][1].toString().replace('"slots":','"slots": [], "slots":'))]]
  ];
  for(const b of [rail,wrong])
    altered.push([[record.name,b],['Project.json',project([{...record,sha256:hash(b)}])]]);
  for(const edits of [{name:'SK60v120.wav'},{rate:48000},{channels:1},{frames:1},{encoding:'PCM16'},
    {pitch_hint_hz:123},{rights:'approved'},{approved:true},{notes:[0,127]}])
    altered.push([partial[0],['Project.json',project([{...record,...edits}])]]);
  for(const list of altered) assert.match(await open(el,zip(list)),/unchanged/);
  assert.equal(el('export').disabled,true);
});
test('revoke, cancel, hidden panel, replaced selection and untrusted click',async()=>{
  for(const action of ['revoke','cancel','hide','change','untrusted']){
    const {el,downloads}=make();
    let finish;
    const f=file(zip(partial)), data=await f.arrayBuffer();
    f.arrayBuffer=()=>new Promise(r=>{finish=r;});
    choose(el,f);
    const pending=el('resume').onclick({isTrusted:action!=='untrusted'});
    if(action==='untrusted') assert.equal(finish,undefined);
    else {
      assert.equal(el('resume').disabled,true);
      if(action==='revoke'){el('consent').checked=false;el('consent').onchange();}
      if(action==='cancel')el('cancel').onclick(event);
      if(action==='hide')el('map').hidden=true;
      if(action==='change')el('json').files=[file(portable)];
      finish(data);
    }
    await pending;
    assert.equal(el('export').disabled,true);assert.equal(downloads.length,0);
  }
});
test('revoke during replacement confirmation leaves partial PCM and export gate intact',async()=>{
  let confirms=0;
  const {el,downloads}=make(()=>{
    confirms++;
    el('consent').checked=false;
    el('consent').onchange();
    return true;
  });
  assert.match(await open(el,zip(partial)),/Reopened 1/);
  const second=zip([entries[1],['Project.json',project([JSON.parse(manifest).slots[1]])]]);
  assert.match(await open(el,second),/Cancelled/);
  assert.equal(confirms,1);
  assert.equal(el('zip').disabled,true);
  await el('export').onclick(event);
  assert.deepEqual(Buffer.from(await downloads.pop().arrayBuffer()),partial[1][1]);
});
